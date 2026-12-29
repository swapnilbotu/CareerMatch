"""CareerMatch web application."""
import os
import re
import secrets
import time
from datetime import datetime
from urllib.parse import urlencode
from xml.etree.ElementTree import Element, SubElement, tostring

import requests
from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, Response, session, url_for

from catalog import CAREERS, INTERESTS, SKILLS, STRENGTHS, PERSONALITY, recommendations, resolve_career, slugify
import utils
from occupations import OCCUPATIONS

load_dotenv()
SITE_URL = "https://careermatch.swapnilbotu.com"
app = Flask(__name__, static_folder="public/static", static_url_path="/static")
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("VERCEL")),
    MAX_CONTENT_LENGTH=16 * 1024,
    SEND_FILE_MAX_AGE_DEFAULT=86400,
    CAREER_BOT_ENABLED=os.getenv("CAREER_BOT_ENABLED", "false").lower() == "true",
)

BADGES = {
    "quiz_completed": {"name": "Career Explorer", "description": "Completed the career quiz", "icon": "🎯"},
    "chat_engaged": {"name": "Career Conversationalist", "description": "Had a career guidance chat", "icon": "💬"},
    "opportunity_found": {"name": "Opportunity Seeker", "description": "Explored volunteering resources", "icon": "🔍"},
    "career_researched": {"name": "Career Researcher", "description": "Researched a specific career path", "icon": "📚"},
}

def seo(title, description, path, index=True, breadcrumbs=None):
    url = SITE_URL + path
    schema = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": "CareerMatch", "url": SITE_URL + "/"},
    ]
    if path == "/":
        schema.append({"@context": "https://schema.org", "@type": "WebApplication",
            "name": "CareerMatch", "url": url, "description": description,
            "applicationCategory": "EducationalApplication", "operatingSystem": "Any",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "creator": {"@type": "Person", "name": "Swapnil Botu", "url": "https://swapnilbotu.com/"}})
    if breadcrumbs:
        schema.append({"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": name, "item": SITE_URL + p}
                for i, (name, p) in enumerate(breadcrumbs, start=1)]})
    return {"title": title, "description": description, "canonical": url, "index": index, "schema": schema if index else []}

HOME_SEO = seo("CareerMatch | Free Tech Career Quiz & AI Career Guide",
    "Explore technology and computer science careers with CareerMatch. Take a free career quiz, discover career paths, and ask an AI career advisor.", "/")

@app.context_processor
def global_context():
    return {"site_url": SITE_URL, "site_year": datetime.now().year,
            "career_slug": slugify, "resolve_career": resolve_career,
            "csrf_token": csrf_token, "career_bot_enabled": app.config["CAREER_BOT_ENABLED"]}

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(24)
    return session["csrf_token"]

def validate_csrf():
    supplied = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    if not expected or not secrets.compare_digest(supplied, expected):
        abort(400)

@app.before_request
def canonical_host():
    if request.host.split(":")[0].lower() in {"careermatchai.xyz", "www.careermatchai.xyz"}:
        path = request.full_path if request.query_string else request.path
        return redirect(SITE_URL + path, code=308)

@app.after_request
def response_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.endpoint in {"chatbot", "reset_chat", "volunteer_opportunities"} or request.method == "POST" or response.status_code >= 400:
        response.headers["X-Robots-Tag"] = "noindex, follow"
        response.headers["Cache-Control"] = "private, no-store"
    return response

@app.get("/robots.txt")
def robots():
    return Response(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n", mimetype="text/plain",
                    headers={"Cache-Control":"public, max-age=3600"})

@app.get("/sitemap.xml")
def sitemap():
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    paths = ["/", "/quiz", "/career-explorer", "/faq"] + [f"/career/{c['slug']}" for c in CAREERS]
    for path in paths:
        SubElement(SubElement(root, "url"), "loc").text = SITE_URL + path
    return Response(tostring(root, encoding="utf-8", xml_declaration=True), mimetype="application/xml",
                    headers={"Cache-Control":"public, max-age=3600"})

@app.get("/favicon.ico")
def favicon():
    return redirect(url_for("static", filename="img/favicon.ico"), code=301)

def get_user_progress():
    if "progress" not in session:
        session["progress"] = {"badges": [], "completed_steps": [], "last_activity": datetime.now().isoformat()}
    return session["progress"]

def award_badge(badge_id):
    progress = get_user_progress()
    if badge_id not in progress["badges"]:
        progress["badges"].append(badge_id)
        session.modified = True

@app.get("/")
def index():
    progress = get_user_progress()
    return render_template("index.html", progress=progress, all_badges=BADGES, seo=HOME_SEO)

@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    meta = seo("Free Tech Career Quiz for Students | CareerMatch",
        "Answer four questions about your interests, skills, problem-solving style and work preferences to explore computer science and technology careers.", "/quiz")
    if request.method == "POST":
        validate_csrf()
        interest, skill, strength, personality = (request.form.get(k, "") for k in ("interests","skills","strengths","personality"))
        if any(answer not in options for answer, options in [(interest,INTERESTS),(skill,SKILLS),(strength,STRENGTHS),(personality,PERSONALITY)]):
            return render_template("quiz.html", seo=meta, error="Please answer all four questions."), 400
        session["programming_interest"] = interest
        award_badge("quiz_completed")
        return render_template("results.html", careers=recommendations(interest, skill, strength, personality),
            seo=seo("Your Career Recommendations | CareerMatch", "Explore your personalized career suggestions.", "/quiz", index=False))
    return render_template("quiz.html", seo=meta)

@app.get("/career-explorer")
def career_explorer():
    groups = {}
    for career in CAREERS:
        groups.setdefault(career["category"], []).append(career)
    return render_template("career_explorer.html", career_categories=groups, seo=seo(
        "Explore Technology Careers & Skills | CareerMatch",
        "Browse technology careers in software development, data science, artificial intelligence, cybersecurity, cloud computing, and more.",
        "/career-explorer", breadcrumbs=[("Home","/"),("Career Explorer","/career-explorer")]))

@app.get("/career/<path:career_name>")
def career_details(career_name):
    career = resolve_career(career_name)
    if not career:
        abort(404)
    if career_name != career["slug"]:
        return redirect(url_for("career_details", career_name=career["slug"]), code=301)
    award_badge("career_researched")
    occupation_code = OCCUPATIONS[career["slug"]]
    data = utils.get_career_data(occupation_code)
    # Always show the curated description; unavailable salary data is never invented.
    career_data = {"description":career["description"], "source_available":False, "occupation_code":occupation_code}
    if data:
        career_data.update({k:v for k,v in data.items() if v})
        career_data["source_available"] = True
        career_data["occupation_description"] = data.get("description")
        career_data["description"] = career["description"]
    path = f"/career/{career['slug']}"
    description = f"Explore a career as a {career['title']}: {career['description']} Learn about skills, training, and next steps."
    return render_template("career_details.html", career=career["title"], career_data=career_data, current_career=career,
        seo=seo(f"{career['title']}: Skills, Education & Career Guide | CareerMatch", description, path,
                breadcrumbs=[("Home","/"),("Career Explorer","/career-explorer"),(career["title"],path)]))

@app.get("/faq")
def faq():
    return render_template("faq.html", seo=seo("Frequently Asked Questions | CareerMatch",
        "Learn how CareerMatch's career quiz, AI advisor, career profiles and volunteering resources work.", "/faq",
        breadcrumbs=[("Home","/"),("FAQ","/faq")]))

@app.get("/volunteer")
def volunteer_opportunities():
    career = resolve_career(request.args.get("career", ""))
    if not career:
        return redirect(url_for("career_explorer"))
    zip_code = request.args.get("zip_code", "").strip()
    radius = request.args.get("radius", 25, type=int)
    radius = radius if radius in {10,25,50,100} else 25
    error = None
    opportunities = []
    if zip_code:
        if not re.fullmatch(r"\d{5}",zip_code):
            error = "Enter a valid five-digit US ZIP code."
        else:
            award_badge("opportunity_found")
            query = urlencode({"q":f"{career['title']} volunteer opportunities near {zip_code}"})
            opportunities = [
                {"title":"Find local volunteer opportunities","description":"Search for current openings and check each organization's eligibility and requirements.",
                 "link":"https://www.google.com/search?"+query},
                {"title":"VolunteerMatch","description":"Browse volunteer listings from participating organizations.","link":"https://www.volunteermatch.org/"},
                {"title":"Open source projects","description":"Explore beginner-friendly public contributions, from anywhere.","link":"https://github.com/topics/good-first-issue"},
            ]
    return render_template("volunteer.html", career=career["title"], current_career=career, zip_code=zip_code,
        radius=radius, opportunities=opportunities, error=error,
        seo=seo("Volunteer Resources | CareerMatch","Explore volunteering resources relevant to your career interests.", "/volunteer",index=False))

def get_chat_response(message, career, history):
    key = os.getenv("GOOGLE_API_KEY")
    if not key:
        app.logger.warning("Gemini API key is not configured")
        return "The AI advisor is temporarily unavailable. You can still use the career explorer and career quiz."
    contents = [{"role":"user" if msg["role"]=="user" else "model","parts":[{"text":msg["content"]}]} for msg in history[-4:]]
    contents.append({"role":"user","parts":[{"text":message}]})
    body = {"systemInstruction":{"parts":[{"text":(
        f"You are CareerMatch, a friendly educational tech career advisor for students. Focus on {career}. "
        "Give a concise, specific answer in plain text, 2–3 realistic next steps, and a credible resource when useful. "
        "Do not request personal information, invent current statistics, or guarantee employment. "
        "Be honest about uncertainty. Aim for under 140 words."
    )}]}, "contents":contents, "generationConfig":{"maxOutputTokens":600,"temperature":0.5}}
    model_name = os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+",model_name):
        model_name = "gemini-3.5-flash-lite"
    try:
        response = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
            json=body, headers={"x-goog-api-key":key}, timeout=(3,18))
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        answer = "\n".join(part["text"] for part in parts if part.get("text") and not part.get("thought")).strip()
        if answer:
            return answer[:1200]
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        # Log status only: response bodies and exceptions may contain sensitive data.
        app.logger.warning("Gemini API returned HTTP %s", status)
    except requests.RequestException as exc:
        app.logger.warning("Gemini connection failure: %s", type(exc).__name__)
    except (ValueError, IndexError, KeyError, TypeError):
        app.logger.warning("Gemini did not return a usable text response")
    return "The AI advisor couldn't connect right now. Please try again shortly or explore careers and the career quiz."

@app.route("/chatbot/", defaults={"career":"general"}, methods=["GET","POST"])
@app.route("/chatbot/<path:career>", methods=["GET","POST"])
def chatbot(career):
    selected = resolve_career(career)
    if career != "general" and not selected:
        return redirect(url_for("chatbot",career="general"))
    slug = selected["slug"] if selected else "general"
    display = selected["title"] if selected else "technology careers"
    if request.method == "GET" and career != slug:
        return redirect(url_for("chatbot",career=slug) + ("?" + request.query_string.decode("utf-8","replace") if request.query_string else ""), code=302)
    if not app.config["CAREER_BOT_ENABLED"]:
        return render_template("chatbot.html", career=display, career_key=slug,
            current_career=selected, chat_history=[], now=datetime.now(), prompt="", error=None,
            seo=seo("AI Career Advisor | CareerMatch","The Career Bot is temporarily unavailable.", "/chatbot/",index=False)), (503 if request.method == "POST" else 200)
    if session.get("chat_career") != slug:
        session["chat_history"] = []
        session["chat_career"] = slug
    history = session.get("chat_history", [])
    prompt = request.args.get("initial_message") or request.args.get("question") or ""
    if not prompt and request.args.get("initial_prompt_for_career"):
        prompt = f"How can I get started in {display}?"
    error = None
    if request.method=="POST":
        validate_csrf()
        message = request.form.get("message","").strip()
        if not message or len(message)>600:
            error = "Enter a message of up to 600 characters."
        elif time.time() - session.get("last_chat_at", 0) < 4:
            error = "Please wait a few seconds before sending another message."
        else:
            session["last_chat_at"] = time.time()
            reply = get_chat_response(message,display,history)
            stamp = datetime.now().strftime("%I:%M %p")
            history = (history + [{"role":"user","content":message,"time":stamp},
                {"role":"assistant","content":reply,"time":stamp}])[-4:]
            session["chat_history"] = history
            award_badge("chat_engaged")
            return redirect(url_for("chatbot",career=slug), code=303)
    return render_template("chatbot.html", career=display, career_key=slug, current_career=selected,
        chat_history=history, now=datetime.now(), prompt=prompt[:600], error=error,
        seo=seo("AI Career Advisor | CareerMatch","Ask questions about technology careers and explore practical next steps.", "/chatbot/",index=False))

@app.get("/reset-chat/<path:career>")
def reset_chat(career):
    session.pop("chat_history",None)
    session.pop("chat_career",None)
    return redirect(url_for("chatbot",career=career))

@app.errorhandler(404)
def not_found(error):
    return render_template("404.html",seo=seo("Page Not Found | CareerMatch","Find career guidance and explore technology careers on CareerMatch.","/",index=False)),404

if __name__ == "__main__":
    app.run()
