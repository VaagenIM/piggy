import unittest

from piggy.caching import remove_empty_lightbox_links


class LightboxTest(unittest.TestCase):
    def test_empty_links_next_to_videos_are_removed(self):
        video = '<div class=video-container><iframe src="https://www.youtube-nocookie.com/embed/x"></iframe></div>'
        for link in (
            '<a class=glightbox data-type=image href="https://www.youtube-nocookie.com/embed/x"></a>',
            '<a class="glightbox" href="https://www.youtube-nocookie.com/embed/x"> </a>',
        ):
            self.assertEqual(remove_empty_lightbox_links(f"<p>{link}</p>{video}"), f"<p></p>{video}")

    def test_links_with_images_and_other_links_are_kept(self):
        for html in (
            '<a class="glightbox" href="a.svg"><img src="a.svg"></a>',
            '<a href="#glightbox"></a>',
            '<a id="anchor"></a>',
        ):
            self.assertEqual(remove_empty_lightbox_links(html), html)


if __name__ == "__main__":
    unittest.main()
