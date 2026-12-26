"""The launcher's button shapes are anti-aliased (es_theme.SmoothDraw)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
import es_theme as th


class Smooth(unittest.TestCase):
    def test_edges_are_soft_and_the_inside_solid(self):
        img = Image.new("RGBA", (40, 40), (0, 0, 0, 255))
        d = th.SmoothDraw(img)
        d.ellipse([5, 5, 25, 25], fill=(255, 255, 255))
        reds = {p[0] for p in img.crop((0, 0, 40, 40)).getdata()}
        self.assertEqual(img.getpixel((15, 15))[0], 255)
        self.assertEqual(img.getpixel((0, 0))[0], 0)
        self.assertTrue(any(0 < v < 255 for v in reds))

    def test_shapes_that_leave_the_image_are_clipped(self):
        d = th.SmoothDraw(Image.new("RGBA", (30, 30)))
        d.line([-4, -4, 40, 40], fill=(255, 255, 255), width=3)
        d.polygon([(0, 0), (29, 0), (15, 40)], outline=(255, 255, 255), width=2)
        d.rounded_rectangle((-3, 20, 50, 29), 5, fill=(9, 9, 9))


if __name__ == "__main__":
    unittest.main()
