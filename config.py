"""One place to read secrets: Streamlit Cloud secrets first, then local .env."""
import os


def get_key(name):
    try:
        import streamlit as st
        if name in st.secrets:
            return st.secrets[name]
    except Exception:  # not running inside Streamlit, or no secrets file
        pass
    if os.path.exists(".env"):
        for line in open(".env", encoding="utf-8"):
            k, _, v = line.strip().partition("=")
            if k == name and v:
                return v
    return os.environ.get(name)


if __name__ == "__main__":  # self-check: prints whether a key is set, never the key itself
    for n in ("GROQ_API_KEY", "YOUTUBE_API_KEY"):
        print(n, "SET" if get_key(n) else "missing")
