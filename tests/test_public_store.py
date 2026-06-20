import unittest

from panini_monitor.public_store import PublicStoreClient


class PublicStoreClientTest(unittest.TestCase):
    def test_extracts_and_deduplicates_items_with_real_link(self):
        source = r'''
        <a href="https:\/\/articulo.mercadolibre.com.ar\/MLA-1742626443-producto-_JM">Producto</a>
        {"item_id":"MLA1742626443"}
        '''

        publications = PublicStoreClient._parse(source, "https://example.com/store")

        self.assertEqual(len(publications), 1)
        self.assertEqual(publications[0].id, "MLA1742626443")
        self.assertIn("MLA-1742626443", publications[0].permalink)

    def test_uses_fallback_link_when_page_has_only_item_id(self):
        publications = PublicStoreClient._parse(
            '{"item_id":"MLA110036791334"}', "https://example.com/store"
        )

        self.assertEqual(
            publications[0].permalink,
            "https://articulo.mercadolibre.com.ar/MLA110036791334",
        )


if __name__ == "__main__":
    unittest.main()
