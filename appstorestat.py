# app.py
# ============================================
# Apple App Store Reviews Scraper (Streamlit)
# ============================================

import csv
import json
import logging
import os
import time
from datetime import datetime
from io import StringIO
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

import streamlit as st

# ============================================
# STREAMLIT PAGE
# ============================================

st.set_page_config(
    page_title="App Store Reviews Scraper",
    layout="wide"
)

st.title("📱 Apple App Store Reviews Scraper")

st.markdown("""
Collect App Store reviews by App ID from all available App Store regions.
""")

# ============================================
# CONFIG
# ============================================

REQUEST_DELAY = 1.0
MAX_RETRIES = 3
PAGE_LIMIT = 10

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)

COUNTRIES = [
    "us", "gb", "de", "fr", "it", "es", "nl", "jp",
    "kr", "cn", "ca", "au", "br", "mx", "ru", "tr",
    "pl", "se", "no", "dk", "fi", "ch", "at", "be",
    "pt", "gr", "ie", "nz", "za", "sg", "hk", "tw",
    "in", "th", "id", "my", "ph", "vn"
]

LOG_FILE = "scraper.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

# ============================================
# UI
# ============================================

col1, col2, col3 = st.columns(3)

with col1:
    app_id = st.text_input(
        "App Store App ID",
        placeholder="686449807"
    )

with col2:
    start_date = st.date_input(
        "Start Date",
        value=datetime(2024, 1, 1)
    )

with col3:
    end_date = st.date_input(
        "End Date",
        value=datetime.now()
    )

start_button = st.button("🚀 Start Scraping")

# ============================================
# HELPERS
# ============================================

def make_request(url):

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            req = Request(
                url,
                headers={
                    "User-Agent": USER_AGENT
                }
            )

            with urlopen(req, timeout=30) as response:
                return response.read().decode("utf-8")

        except HTTPError as e:
            logging.error(f"HTTPError {e.code}: {url}")

        except URLError as e:
            logging.error(f"URLError: {e.reason}")

        except Exception as e:
            logging.error(f"Unexpected error: {e}")

        time.sleep(2 * attempt)

    return None


def parse_review(entry, country):

    try:

        review_id = entry.get("id", {}).get("label", "")

        review_title = entry.get("title", {}).get("label", "")

        review_text = entry.get("content", {}).get("label", "")

        username = entry.get(
            "author",
            {}
        ).get(
            "name",
            {}
        ).get(
            "label",
            ""
        )

        rating = entry.get(
            "im:rating",
            {}
        ).get(
            "label",
            ""
        )

        version = entry.get(
            "im:version",
            {}
        ).get(
            "label",
            ""
        )

        review_date_raw = entry.get(
            "updated",
            {}
        ).get(
            "label",
            ""
        )

        review_url = entry.get(
            "link",
            {}
        ).get(
            "attributes",
            {}
        ).get(
            "href",
            ""
        )

        review_date = ""

        try:
            dt = datetime.strptime(
                review_date_raw,
                "%Y-%m-%dT%H:%M:%S-07:00"
            )

            review_date = dt.strftime("%Y-%m-%d")

        except:
            pass

        return {
            "review_id": review_id,
            "username": username,
            "review_title": review_title,
            "review_text": review_text,
            "rating": rating,
            "version": version,
            "review_date": review_date,
            "country": country,
            "review_url": review_url,
        }

    except Exception as e:
        logging.error(f"Review parse error: {e}")
        return None


def is_date_in_range(review_date, start_dt, end_dt):

    try:

        dt = datetime.strptime(
            review_date,
            "%Y-%m-%d"
        )

        return start_dt <= dt <= end_dt

    except:
        return False


def fetch_reviews(app_id, start_dt, end_dt):

    all_reviews = {}
    total_new = 0

    progress_bar = st.progress(0)
    status_text = st.empty()

    for country_index, country in enumerate(COUNTRIES):

        status_text.info(f"🌍 Country: {country}")

        logging.info(f"Country start: {country}")

        for page in range(1, PAGE_LIMIT + 1):

            url = (
                f"https://itunes.apple.com/"
                f"{country}/rss/customerreviews/"
                f"page={page}/id={app_id}/"
                f"sortby=mostrecent/json"
            )

            data = make_request(url)

            if not data:
                continue

            try:
                payload = json.loads(data)

            except Exception as e:
                logging.error(f"JSON error: {e}")
                continue

            feed = payload.get("feed", {})
            entries = feed.get("entry", [])

            if not entries:
                break

            if len(entries) > 1:
                entries = entries[1:]

            for entry in entries:

                review = parse_review(entry, country)

                if not review:
                    continue

                if not review["review_id"]:
                    continue

                if not is_date_in_range(
                    review["review_date"],
                    start_dt,
                    end_dt
                ):
                    continue

                review_id = review["review_id"]

                if review_id not in all_reviews:
                    all_reviews[review_id] = review
                    total_new += 1

            time.sleep(REQUEST_DELAY)

        progress = (country_index + 1) / len(COUNTRIES)

        progress_bar.progress(progress)

    status_text.success("✅ Scraping completed")

    return list(all_reviews.values())


def reviews_to_csv(reviews):

    output = StringIO()

    fieldnames = [
        "review_id",
        "username",
        "review_title",
        "review_text",
        "rating",
        "version",
        "review_date",
        "country",
        "review_url",
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fieldnames
    )

    writer.writeheader()

    for review in reviews:
        writer.writerow(review)

    return output.getvalue()


# ============================================
# MAIN
# ============================================

if start_button:

    if not app_id.isdigit():

        st.error("App ID must be numeric")
        st.stop()

    start_dt = datetime.combine(
        start_date,
        datetime.min.time()
    )

    end_dt = datetime.combine(
        end_date,
        datetime.max.time()
    )

    st.info("Starting scraper...")

    logging.info("Scraper started")

    reviews = fetch_reviews(
        app_id,
        start_dt,
        end_dt
    )

    if not reviews:

        st.warning("No reviews found")
        st.stop()

    reviews = sorted(
        reviews,
        key=lambda x: x["review_date"],
        reverse=True
    )

    st.success(
        f"Collected {len(reviews)} reviews"
    )

    st.dataframe(reviews)

    csv_data = reviews_to_csv(reviews)

    st.download_button(
        label="⬇ Download CSV",
        data=csv_data.encode("utf-8-sig"),
        file_name=f"reviews_{app_id}.csv",
        mime="text/csv"
    )

    st.info(f"Log file: {LOG_FILE}")