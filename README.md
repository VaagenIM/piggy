# piggy - Oppgavebank for IKT & IM VG1/VG2

> [!IMPORTANT]
> **This is the old Piggy. It is archived and no longer updated.**
>
> - **The new Piggy:** https://piggy.iktim.no
> - **The new code and content:** [piggy2.0](https://github.com/VaagenIM/piggy2.0) and [piggybank2.0](https://github.com/VaagenIM/piggybank2.0). Both are private, so the links only work if you have access.
> - **The old site:** still available at https://vaagenim.github.io/piggy/

Install dev:

```bash
uv sync --all-extras --upgrade
uv run pre-commit install
npm i
```

Or just run the `install.sh` script

## Documentation

- [Folder `meta.json` reference](docs/METADATA.md)
- [Assignment frontmatter reference](docs/ASSIGNMENT_FRONTMATTER.md)
- [Emotes (`:name:` shortcodes)](docs/EMOTES.md)

## Bøker og kapitler

Et tema kan ha et `book`-objekt i `meta.json`, med `title`, `contents` og en ordnet `chapters`-liste. `contents` peker på innholdssiden. Hvert kapittel har `title`, `page` og `anchor`. Sidestiene er relative til innholdsroten, med `.md`; `anchor` er en eksplisitt HTML-ID uten `#`, for eksempel `<a id="kapittel-3"></a>` i Markdown-kilden. Kapittelnummeret følger plasseringen i lista, uavhengig av filenes Level-numre.

Flere kapitler kan bruke samme side med ulike ankere, også på tvers av temaer. Bokmedlemssider får en meny med «Innhold» og «Kapittel 1» til N, samt forrige/neste. Andre sider beholder nivåvelgeren. Eksisterende adresser beholdes; innhold kopieres ikke. På GitHub Pages følger navigasjonen gjeldende språk når målsiden har en oversettelse, og faller ellers tilbake til standardspråket. [Bokkontrakten](piggy/books.py) validerer sidemål, offentlig synlighet, ankere og entydig medlemskap ved oppstart, også før statisk bygging. Appen med bokstøtten må være installert før et bokkart tas i bruk.
