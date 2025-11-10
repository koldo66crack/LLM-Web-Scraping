import sys
import traceback

from renthop_url_collector import main as collect_urls
from renthop_detail_scraper import main as extract_details


def run_all():
    print("========== PHASE 1: Collecting Listing URLs ==========")
    try:
        collect_urls()
    except Exception as e:
        print("[ERROR] Phase 1 failed:", e)
        traceback.print_exc()
        sys.exit(1)
    print("\n========== PHASE 2: Extracting Listing Details ==========")
    try:
        extract_details()
    except Exception as e:
        print("[ERROR] Phase 2 failed:", e)
        traceback.print_exc()
        sys.exit(1)
    print("\nAll phases completed successfully.")


if __name__ == "__main__":
    run_all() 