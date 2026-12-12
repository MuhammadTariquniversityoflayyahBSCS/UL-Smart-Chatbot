# UL Smart Chatbot
AI assistant for the University of Layyah. Flask + Gemini 2.5 Flash, knowledge-base search with a live ul.edu.pk search fallback.

## Run locally
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      (then put your key inside)
set GEMINI_API_KEY=your_key && python app.py
```
Open http://localhost:5000. Add real university text to `data/university_data.txt` (blank line between topics).

Team: Muhammad Tariq, Muhammad Farhan, Musraf Parveez, Sadaqat Majeed.
