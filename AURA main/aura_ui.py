"""Compatibility launcher for the main AURA application.

The former standalone avatar demo had its own UI and did not use the
production HUD. Route this entry point through main.py so both launch commands
show the same interface.
"""

from main import main


if __name__ == "__main__":
    main()
