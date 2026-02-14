# app.py
import os
import re
from datetime import date

import streamlit as st
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

from mcp_tools import (
    get_weather_forecast,
    get_city_summary,
    get_flight_options_link,
    get_hotel_options_link,
)

# ----------------------------
# ENV + PAGE SETUP
# ----------------------------
load_dotenv()

st.set_page_config(page_title="MCP Trip Planner", page_icon="🧳", layout="wide")
st.title("🧳 MCP Trip Planner Agent")
st.write("Enter a trip request like: **Plan a 3-day trip to Tokyo in May**")

# ----------------------------
# HELPERS
# ----------------------------
def parse_trip_request(prompt: str):
    """
    Very simple parser:
    - Extract days (e.g., '3-day' or '3 day')
    - Extract city (text after 'to' until 'in <month>' or end)
    - Extract month (e.g., 'May')
    """
    days = 3
    city = None
    month = None

    # Days: "3-day" or "3 day"
    m_days = re.search(r"(\d+)\s*-\s*day|(\d+)\s*day", prompt.lower())
    if m_days:
        days = int(m_days.group(1) or m_days.group(2))

    # City: "to Tokyo" or "to New York"
    m_city = re.search(r"\bto\s+([A-Za-z\s]+?)(\s+in\s+|\s*$)", prompt, re.IGNORECASE)
    if m_city:
        city = m_city.group(1).strip()

    # Month: "in May"
    m_month = re.search(
        r"\bin\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b",
        prompt,
        re.IGNORECASE,
    )
    if m_month:
        month = m_month.group(1).capitalize()

    return days, city, month


def pick_dates_for_month(days: int, month: str):
    """
    Choose a reasonable date range in the requested month.
    For lab use: start on 10th and end after <days>.
    Uses current year or next year if month already passed.
    """
    today = date.today()
    year = today.year

    month_map = {
        "January": 1,
        "February": 2,
        "March": 3,
        "April": 4,
        "May": 5,
        "June": 6,
        "July": 7,
        "August": 8,
        "September": 9,
        "October": 10,
        "November": 11,
        "December": 12,
    }

    m = month_map.get(month, today.month)

    # If month already passed, use next year
    if m < today.month:
        year += 1

    start_day = 10
    start = date(year, m, start_day)
    end = date(year, m, start_day + days)

    return start.isoformat(), end.isoformat()


def generate_final_plan_with_llm(
    city: str,
    days: int,
    month: str,
    dates: tuple,
    weather: dict,
    summary: dict,
    flight: dict,
    hotel: dict,
):
    """
    Uses Gemini to generate the final response in the faculty-required structure.
    Returns the LangChain result object (often AIMessage).
    """
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        raise ValueError("GEMINI_API_KEY is missing in .env")

    llm = ChatGoogleGenerativeAI(
        model="models/gemini-flash-latest",
        google_api_key=gemini_key,
        temperature=0.4,
    )

    start_date, end_date = dates

    prompt = f"""
You are a travel planning assistant. Produce the output in EXACTLY this structure:

1) City significance paragraph (1 paragraph only)
2) Current weather + forecast during trip (bullet points)
3) Travel dates (start and end)
4) Flight options (provider + link)
5) Hotel options (provider + link)
6) Day-by-day trip plan for {days} days (bulleted under each day)

Rules:
- Use the city summary provided.
- Do not invent weather numbers; use the weather data exactly as provided.
- Keep it clear, readable, and lab-submission friendly.

DATA:
CITY: {city}

CITY_SUMMARY: {summary}

WEATHER: {weather}

TRAVEL_DATES:
- Start: {start_date}
- End: {end_date}

FLIGHT_LINK: {flight}
HOTEL_LINK: {hotel}
"""
    return llm.invoke(prompt)


def llm_content_to_text(result) -> str:
    """
    Convert LangChain AIMessage or mixed content into plain text for clean display.
    Handles:
    - AIMessage with .content as string
    - AIMessage with .content as list[{"type":"text","text":...}]
    - fallback to str()
    """
    if hasattr(result, "content"):
        content = result.content

        # If content is already a string
        if isinstance(content, str):
            return content

        # If content is a list of parts (common with Gemini)
        if isinstance(content, list):
            texts = []
            for part in content:
                if isinstance(part, dict) and "text" in part:
                    texts.append(part["text"])
                else:
                    texts.append(str(part))
            return "\n".join(texts)

        return str(content)

    return str(result)


# ----------------------------
# UI
# ----------------------------
user_prompt = st.text_input("Trip request", value="Plan a 3-day trip to Tokyo in May")

if st.button("Generate Trip Plan"):
    days, city, month = parse_trip_request(user_prompt)

    if not city or not month:
        st.error("Please use a prompt like: 'Plan a 3-day trip to Tokyo in May' (must include city and month).")
    else:
        # Generate example travel dates
        start_date, end_date = pick_dates_for_month(days, month)

        # Tool calls
        weather = get_weather_forecast(city)
        summary = get_city_summary(city, sentences=3)

        # For lab: fixed origin city (you can make this a UI input later)
        flight = get_flight_options_link("Sydney", city, start_date, end_date)
        hotel = get_hotel_options_link(city, start_date, end_date)

        # Debug panel (good for screenshots)
        with st.expander("🔎 Tool Outputs (debug)"):
            st.write("Weather:", weather)
            st.write("City Summary:", summary)
            st.write("Flight:", flight)
            st.write("Hotel:", hotel)

        # Final LLM response
        try:
            result = generate_final_plan_with_llm(
                city=city,
                days=days,
                month=month,
                dates=(start_date, end_date),
                weather=weather,
                summary=summary,
                flight=flight,
                hotel=hotel,
            )

            st.subheader("✅ Trip Plan Output")
            st.markdown(llm_content_to_text(result))

        except Exception as e:
            st.error(f"LLM call failed: {e}")

