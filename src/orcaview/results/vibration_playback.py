"""Display parameters shared by interactive and exported vibrational motion."""

DEFAULT_AMPLITUDE = .35  # Maximum atomic displacement, angstrom.
DEFAULT_SPEED = 1.  # Display cycles per second.
AMPLITUDE_RANGE = (.01, 1.)
SPEED_RANGE = (.1, 3.)


def latest_group_index(groups):
    """Return the index of the last printed group with usable displacements."""
    return max(range(len(groups)), key=lambda index: groups[index].frequency_line)
