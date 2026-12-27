"""Runs before the rest of the app: opened from the disk image, Wemute installs itself instead."""
from wemute.relocate import hand_over

hand_over()
