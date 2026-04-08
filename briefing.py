import sys

from app.briefing_service import run_briefing


if __name__ == "__main__":
    run_briefing(use_demo_data="--demo" in sys.argv)
