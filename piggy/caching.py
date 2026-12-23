import os
import re
from pathlib import Path, PurePosixPath
from urllib.parse import unquote
from typing import Callable, Optional

from flask import Response, render_template
from frozendict import deepfreeze
from turtleconverter import mdfile_to_sections, ConversionError

from piggy import (
    ASSIGNMENT_ROUTE,
    MEDIA_ROUTE,
    AssignmentTemplate,
    PIGGYBANK_FOLDER,
    Visibility,
)
from piggy.assignment_ui import (
    build_assignment_brief,
    build_assignment_navigation,
    get_assignment_ui_labels,
)
from piggy.emotes import EMOTES
from piggy.exceptions import PiggyHTTPException, PiggyErrorException
from piggy.models import LANGUAGES
from piggy.piggybank import (
    get_all_meta_from_path,
    PIGGYMAP,
    BOOK_INDEX,
    get_piggymap_page_from_path,
    get_template_from_path,
    get_piggymap_segment_from_path,
    get_assignment_data_from_path,
    get_referenced_by,
)
from piggy.shortlinks import relativize_shortlinks
from piggy.utils import (
    get_supported_languages,
    generate_summary_from_mkdocs_html,
    normalize_path_to_str,
    lru_cache_wrapper,
    disable_server_side_markdown_exec,
)

# Before any page is rendered: markdown content must never run code on the server
disable_server_side_markdown_exec()


TURTLECONVERTER_STYLESHEET_RE = re.compile(
    r"""
    <link\b
    (?=[^>]*\brel=(?:"stylesheet"|'stylesheet'|stylesheet))
    (?=[^>]*\bhref=(?:"[^"]*/static/turtleconvert/(?:stylesheets/|_markdown_exec_pyodide\.css)[^"]*"|'[^']*/static/turtleconvert/(?:stylesheets/|_markdown_exec_pyodide\.css)[^']*'|[^\s>]*static/turtleconvert/(?:stylesheets/|_markdown_exec_pyodide\.css)[^\s>]*))
    [^>]*>
    """,
    re.IGNORECASE | re.VERBOSE,
)


PYODIDE_EDITOR_LABEL_RE = re.compile(
    r"""(<span\ class=["']?pyodide-bar-item["']?>)Editor(?:\ \(session:\ ([^)<]*)\))?(?=</span>)""",
    re.VERBOSE,
)

# markdown-exec's highlight.js script and themes, unused by piggy's editor script
PYODIDE_UNUSED_ASSETS_RE = re.compile(
    r"""
    <script\b[^>]*\bsrc=["']?[^"'\s>]*/highlight\.js/[^>]*>\s*</script>
    | <link\b[^>]*\bhref=["']?[^"'\s>]*/highlightjs-themes@[^>]*>
    """,
    re.IGNORECASE | re.VERBOSE,
)


def remove_turtleconverter_stylesheets(head: str) -> str:
    """Drop generated turtleconverter CSS links from converted assignment heads."""
    return TURTLECONVERTER_STYLESHEET_RE.sub("", head)


def relabel_pyodide_editors(body: str) -> str:
    """Label pyodide editors "Rediger", only naming the session when a block opts into a shared one."""

    def label(match: re.Match) -> str:
        session = match.group(2)
        suffix = f" (økt: {session})" if session and session != "default" else ""
        return f"{match.group(1)}Rediger{suffix}"

    return PYODIDE_EDITOR_LABEL_RE.sub(label, body)


def remove_unused_pyodide_assets(body: str) -> str:
    """Drop markdown-exec's highlight.js script and theme links."""
    return PYODIDE_UNUSED_ASSETS_RE.sub("", body)


# The lightbox plugin also wraps embedded videos in a link, which ends up empty next to the player
EMPTY_LIGHTBOX_LINK_RE = re.compile(r"<a\b(?=[^>]*\bclass=[\"']?glightbox\b)[^>]*>\s*</a>")


def remove_empty_lightbox_links(body: str) -> str:
    """Drop lightbox links without an image: they can be tabbed to, and show up as a broken slide."""
    return EMPTY_LIGHTBOX_LINK_RE.sub("", body)


FRONTMATTER_RE = re.compile(r"\A(---[ \t]*\n)(.*?)(^(?:---|\.\.\.)[ \t]*(?:\n|\Z))", re.DOTALL | re.MULTILINE)


def get_frontmatter_entry(frontmatter: str, key: str) -> str:
    """Return a top-level frontmatter key with its (indented or listed) value, exactly as written."""
    match = re.search(rf"^{re.escape(key)}:.*\n(?:[ \t-].*\n|[ \t]*\n)*", frontmatter, re.MULTILINE)
    return match.group(0) if match else ""


def inherit_frontmatter_entry(source: Path, key: str) -> Callable[[str], str]:
    """Return a markdown preprocessor that swaps the frontmatter `key` for the one in the source document."""
    source_frontmatter = FRONTMATTER_RE.match(source.read_text(encoding="utf-8"))
    inherited = get_frontmatter_entry(source_frontmatter.group(2), key) if source_frontmatter else ""

    def preprocess(content: str) -> str:
        frontmatter = FRONTMATTER_RE.match(content)
        if not frontmatter:
            return f"---\n{inherited}---\n{content}" if inherited else content
        own = frontmatter.group(2)
        entries = own.replace(get_frontmatter_entry(own, key), "", 1) + inherited
        return frontmatter.group(1) + entries + frontmatter.group(3) + content[frontmatter.end() :]

    return preprocess


# A relative attachments/<file> reference in rendered html: src="...", href='...' or unquoted
ATTACHMENT_REFERENCE_RE = re.compile(r"(?<=[\"'=])attachments/([^\"'\s<>?#]+)")


def use_translated_attachments(body: str, attachments: Path, lang: str) -> str:
    """Point attachment references at their `<name>.<lang>.<ext>` variant where one exists, e.g. a translated quiz."""

    def translated(match: re.Match) -> str:
        name = PurePosixPath(match.group(1))
        variant = name.with_name(f"{name.stem}.{lang}{name.suffix}")
        if (attachments / unquote(str(variant))).is_file():
            return f"attachments/{variant}"
        return match.group(0)

    return ATTACHMENT_REFERENCE_RE.sub(translated, body)


def cache_directory(
    segment: dict,
    fn: Callable[[str, Optional[str]], Response],
    _path: str = "",
):
    """Cache the directory of assignments."""
    for key, value in segment.items():
        print(f"Caching: {_path}/{key}")
        fn(f"{_path}/{key}".strip("/"))

        # If we are just above the assignment level, its children will be the assignments
        if len(_path.split("/")) == AssignmentTemplate.ASSIGNMENT.index - 1:
            for assignment, assignment_data in value.get("data", {}).items():
                # Get the path of the assignment Path object
                assignment_path_obj = segment.get(key, {}).get("data", {}).get(assignment, {}).get("path", Path(""))

                # Set the assignment path to a string with the right url format
                assignment_path = str(f"{_path}/{key}/{assignment}")

                if not assignment_path_obj.exists():
                    raise PiggyErrorException(f"Assignment not found: {assignment_path}")

                fn(assignment_path, "")

                [
                    fn(f"{assignment_path}", lang)
                    for lang in LANGUAGES.keys()
                    if Path(f"{assignment_path_obj.parent}/translations/{lang}/{assignment}.md").exists()
                ]

        # If we are at the assignment level, we are done
        elif len(_path.split("/")) > AssignmentTemplate.ASSIGNMENT.index - 1:
            return

        else:
            cache_directory(value.get("data", {}), fn=fn, _path=f"{_path}/{key}")


def _mdfile_to_sections_with_retry(path: Path, preprocess: Optional[Callable[[str], str]] = None, retries=0) -> dict:
    if retries > 1:
        raise PiggyErrorException(f"Could not render assignment after {retries} retries: {path}")

    try:
        return mdfile_to_sections(
            path,
            docs_folder=PIGGYBANK_FOLDER,
            leading_url=f"/{ASSIGNMENT_ROUTE}",
            normalize_urls=True,
            emojis=EMOTES,
            template=(Path(__file__).parent / "templates" / "assignments" / "tconvert_assignment_base.html"),
            remove_heading=False,
            remove_heading_if_title_matches=True,
            preprocess=preprocess or (lambda content: content),
        )

    except FileNotFoundError:
        # TurtleConverter occasionally removes its temporary copy before
        # cleanup on the first render after app startup. A second build succeeds.
        return _mdfile_to_sections_with_retry(path, preprocess, retries=retries + 1)


@lru_cache_wrapper
def _render_assignment(p: Path, extra_metadata=None) -> Response:
    """Render an assignment from a Path object."""

    extra_metadata = dict(extra_metadata or {})

    if not p.exists():
        raise PiggyHTTPException("Oppgave ikke funnet", status_code=404)

    lang = ""
    assignment_path = p

    if p.parents[1].name == "translations":
        lang = p.parent.name
        assignment_path = p.parents[2] / p.name

    try:
        # relevant_pages is never translated, so translations use the (up to date) list of their source document
        preprocess = inherit_frontmatter_entry(assignment_path, "relevant_pages") if lang else None
        sections = _mdfile_to_sections_with_retry(p, preprocess)
        sections["body"] = relativize_shortlinks(sections["body"])
        sections["head"] = remove_turtleconverter_stylesheets(sections["head"])
        sections["body"] = remove_unused_pyodide_assets(relabel_pyodide_editors(sections["body"]))
        sections["body"] = remove_empty_lightbox_links(sections["body"])
        if lang:
            sections["body"] = use_translated_attachments(
                sections["body"], assignment_path.parent / "attachments", lang
            )
        print("Rendering:", p)

    except ConversionError:
        raise PiggyHTTPException("Feil: Kunne ikke vise oppgave", status_code=500)

    current_language = LANGUAGES.get(lang, "")

    # Get the assignment data
    assignment_data = dict(get_assignment_data_from_path(assignment_path, PIGGYMAP).copy())

    meta = dict(assignment_data.get("meta", {}).copy())

    if "summary" not in meta:
        meta["summary"] = generate_summary_from_mkdocs_html(sections["body"])

    assignment_data.pop("meta")

    all_metadata = dict(
        {
            **meta,
            **get_all_meta_from_path(str(p.parent), PIGGYMAP),
            **extra_metadata,
        }
    )

    # Let translated frontmatter override title and assignment brief fields when present
    for key in ("title", "goal", "deliverables", "done_when", "start_here"):
        if key in sections["meta"]:
            all_metadata[key] = sections["meta"][key]

    relative_assignment_path = assignment_path.resolve().relative_to(PIGGYBANK_FOLDER.resolve()).as_posix()
    book_navigation = BOOK_INDEX.get(relative_assignment_path)
    normalized_topic = normalize_path_to_str(
        assignment_path.parent.resolve().relative_to(PIGGYBANK_FOLDER.resolve()).as_posix(),
        normalize_page_path=True,
        normalize_url=True,
    )
    topic_url = f"/{ASSIGNMENT_ROUTE}/{normalized_topic}"
    use_github_pages = bool(os.environ.get("GITHUB_PAGES", False))
    assignment_navigation = build_assignment_navigation(
        all_metadata.get(AssignmentTemplate.LEVELS_DATA.name),
        assignment_data.get("level"),
        topic_url,
        language=lang,
        github_pages=use_github_pages,
        book_navigation=book_navigation,
        page_type=all_metadata.get("page_type"),
    )
    assignment_brief = build_assignment_brief(all_metadata, language=lang)
    assignment_ui_labels = get_assignment_ui_labels(lang)
    assignment_progress_key = str(meta.get("uuid") or relative_assignment_path)

    render = render_template(
        AssignmentTemplate.ASSIGNMENT.template,
        content=sections,
        meta=all_metadata,
        current_language=current_language,
        supported_languages=get_supported_languages(assignment_path=assignment_path),
        book_navigation=book_navigation,
        assignment_navigation=assignment_navigation,
        assignment_brief=assignment_brief,
        assignment_ui_labels=assignment_ui_labels,
        assignment_progress_key=assignment_progress_key,
        referenced_by=get_referenced_by(meta, assignment_path, PIGGYMAP, lang),
        media_abspath=f"/{MEDIA_ROUTE}/{p.parent}",
        abspath=f"/{ASSIGNMENT_ROUTE}/{p}",
        **assignment_data,  # Unpack the remaining assignment data from piggymap
    )

    return Response(render, mimetype="text/html", status=200)


@lru_cache_wrapper
def _render_assignment_wildcard(path="", lang="", allow_private=False) -> Response:
    """
    Render the webpage for a given path.

    Keeps track of template_type:
    assignments_root, year_level, class_name, subject, topic.

    Gets the relevant piggymap from the path.
    key = child content
    value = dict with relevant child data + meta
    """
    template_type = get_template_from_path(path)
    metadata, segment = get_piggymap_segment_from_path(path, PIGGYMAP)

    # If a piggymap segment is not found, raise a 404
    if not segment:
        raise PiggyHTTPException("Fant ikke siden", status_code=404)

    metadata = {**metadata, **get_all_meta_from_path(path, PIGGYMAP)}
    page = get_piggymap_page_from_path(path, PIGGYMAP)

    media_abspath = f"/{MEDIA_ROUTE}/{path}" if path else f"/{MEDIA_ROUTE}"
    abspath = f"/{ASSIGNMENT_ROUTE}/{path}" if path else f"/{ASSIGNMENT_ROUTE}"

    # If we are at the final level assignment, render the assignment
    if len(path.split("/")) == AssignmentTemplate.ASSIGNMENT.index:
        assignment_visibility = Visibility.from_value(metadata.get("visibility"))
        if not allow_private and assignment_visibility is Visibility.PRIVATE:
            raise PiggyHTTPException("Fant ikke siden", status_code=404)

        # Get the path name with forward slashes
        path_from_segment = normalize_path_to_str(segment.get("path", ""))

        # If the assignment is not found, raise a 404
        if not path_from_segment:
            raise PiggyHTTPException("Oppgave ikke funnet", status_code=404)

        path, assignment = str(path_from_segment).rsplit("/", 1)

        # If a language is specified, set the assignment path to the translation
        if lang:
            assignment = f"translations/{lang}/{assignment}"

        # Render the assignment with the metadata.
        # Metadata must be deepfrozen to be hashable.
        return _render_assignment(
            Path(f"{path}/{assignment}"),
            extra_metadata=deepfreeze(metadata),
        )

    # Render the appropriate template if it is not the final level
    rendered = render_template(
        template_type,
        meta=metadata,
        segment=segment,
        shortlink=page.get("shortlink"),
        path=path,
        media_abspath=media_abspath,
        abspath=abspath,
    )
    return Response(
        rendered,
        200,
    )
