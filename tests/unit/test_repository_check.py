import unittest

from tools.repository.check_repository import forbidden


class RepositoryCheckTests(unittest.TestCase):
    def test_only_curated_demo_videos_may_be_committed(self):
        self.assertFalse(forbidden("videos/l1/titration.mp4"))
        self.assertTrue(forbidden("videos/titration.mp4"))
        self.assertTrue(forbidden("runs/demo/titration.mp4"))
        self.assertTrue(forbidden("src/phybench/tasks/titration/demo.mp4"))
        self.assertTrue(forbidden("videos/l1/run.log"))
        self.assertTrue(forbidden("videos/l1/extra/titration.mp4"))


if __name__ == "__main__":
    unittest.main()
