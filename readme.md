# BriefReady — Quote-Verified Project Brief Review

Built by **Team HyOxyn** (Samaruddhi Nimbalkar, Srushti Jadhav, Mayuri Kamanna) for the **Meet and Hack Hackathon (Round 2 — Final)**.

## What It Does
BriefReady helps freelancers and small teams turn messy client messages (WhatsApp, email, DMs) into an **editable, quote-verified project brief** and a **prioritized list of client questions**—without silently inventing missing requirements.

### 3-Stage Hybrid Pipeline
1. **Stage 1 — Rule-Based Vague-Term Scanner:** Deterministically flags ambiguous words (`modern`, `simple`, `clean`, `ASAP`, etc.) in Python before AI runs.
2. **Stage 2 — Structured AI Extraction:** Uses the Google Gemini API (`gemini-2.5-flash`) to classify requirements across 6 core categories as `Confirmed`, `Unclear`, or `Missing`, citing exact verbatim quotes.
3. **Stage 3 — Code-Level Quote Verifier:** Verifies that every `Confirmed` or `Unclear` quote actually exists in the original pasted text. Any unverified or invented claim is automatically downgraded to `Missing / To be confirmed`.

## Local Setup (Run in 3 Steps)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
