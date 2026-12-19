"""Apka AI (C3): a chat that finds out what someone wants, then offers carts that fit their budget.

The conversation (routes/assistant.py) works like this:
  1. Each message: the AI (ai_mediator.chat) fills in a "brief" (who is eating: me or a squad,
     taste/mood, food, veg, a strict budget and a time) and writes a short acknowledgement in the
     user's own style. The APP then asks the ONE next question (missing() decides which, so an
     answered question is never asked again), from our own templates in English, Hinglish or
     Hindi: the chat answers in the language the user writes in. Without an AI key (or when the AI
     fails, or a person has sent too many messages this hour) simple rules below fill the brief
     instead, labelled "without AI". EVERY field is cleaned here, whoever filled it in.
  2. Guards on the AI (natural chat, 19 Dec): a budget or time the AI fills in must use numbers the
     user typed (the AI never does money maths: "4 log, 200-200" is ₹200 each, never ₹800), and its
     acknowledgement loses every sentence that asks something (the app asks) or holds a number the
     user didn't type (no made-up prices or totals).
  3. When the brief is complete the page asks for carts: the same planner as "Plan our order"
     (squad_planner.plan_order) runs for one person, with the brief as their preferences, at their
     delivery location, against their time. "Show other carts" runs it again without the
     restaurants already shown.
  4. "Use this cart" re-checks the cart (menu, stock, veg, total vs budget, deadline) and makes a
     normal solo cart. A squad brief starts a squad lobby instead (the page does that with the
     existing lobby API, after the user taps "Make the squad"), and the chat then shows the code,
     the link and a message ready to send to friends.

The AI never sees restaurants, dishes or prices in the chat, never does money maths, and never
orders or pays: the person always confirms on the normal cart screens.
"""
import re
import time
from collections import defaultdict, deque
from typing import Optional

from ..schemas import AssistantBrief

MAX_MESSAGES = 12  # only the newest messages go to the AI
MAX_TEXT = 300  # characters per message
AI_TURNS_PER_HOUR = 40  # per person; after that the rules answer (keeps the AI bill predictable)
MAX_REFRESHES = 3  # "Show other carts" per brief (the page counts; the server caps excluded ids)
MAX_ACK = 200  # characters of the AI's acknowledgement we show
FILLER_FOOD = {"kuch", "kuchh", "something", "some", "कुछ"}  # not a food on their own (seen in a real run)

BUDGET_MIN, BUDGET_MAX = 50, 5000
LANGS = ("en", "hinglish", "hi")  # English, Hindi in Latin letters, Hindi in Devanagari

# English texts. The first question opens the chat (the greeting is said once, only there).
QUESTIONS = {
    "who": "Hi! I'm Apka AI. Is this just for you, or shall I make a squad with your friends?",
    "food": "What are you in the mood for? A dish (biryani, rolls, pizza…) or a feeling (spicy, light, comfort food) is enough.",
    "veg": "Veg or non-veg?",
    "budget": "What's your strict budget in rupees? It's the most you'll pay, delivery and tax included.",
    "time": "By when do you need it? Say a time like 9:30 PM, or 'no rush'.",
}
READY_REPLY = "Got it! Finding carts that fit your budget and time…"
SQUAD_READY_REPLY = (
    "Got it! Tap “Make the squad” below: I'll start it with your preferences and give you a message to send your friends."
)
# Solo carts: the planner's fallback "why" is worded for a squad ("Each person's..."), so the chat
# shows this instead (routes/assistant.py).
SOLO_FALLBACK_WHY = "Your cheapest suitable dish (or one you're craving), from the best-rated place that makes your time."

# What the app says after each message, per language. "squad_veg" / "squad_budget": in a squad
# each friend sets their own diet and budget, so we ask about the user's OWN.
TEXTS = {
    "en": {
        "who": "Is this just for you, or shall I make a squad with your friends?",
        "food": QUESTIONS["food"],
        "veg": QUESTIONS["veg"],
        "squad_veg": "Friends choose their own when they join. And you: veg or non-veg?",
        "budget": QUESTIONS["budget"],
        "squad_budget": "What's YOUR budget in rupees? Just your own share, delivery and tax included (friends set theirs).",
        "time": QUESTIONS["time"],
        "sorry": "Sorry, I didn't get that.",
        "ready": READY_REPLY,
        "squad_ready": SQUAD_READY_REPLY,
    },
    "hinglish": {
        "who": "Sirf aapke liye hai, ya dosto ke saath squad banayein?",
        "food": "Kya khaane ka mann hai? Koi dish (biryani, rolls, pizza…) ya mood (spicy, light, comfort food) bata do.",
        "veg": "Veg ya non-veg?",
        "squad_veg": "Dost join karke apna khud chunenge. Aur aap: veg ya non-veg?",
        "budget": "Aapka max budget kitna hai, rupees mein? Delivery aur tax mila ke.",
        "squad_budget": "Aapka apna budget kitna hai, rupees mein? Sirf aapka hissa, delivery aur tax mila ke (dost apna daalenge).",
        "time": "Kitne baje tak chahiye? Jaise 9:30 PM, ya bolo 'koi jaldi nahi'.",
        "sorry": "Sorry, samajh nahi aaya.",
        "ready": "Ho gaya! Chalo, aapke budget aur time ke hisaab se carts dekhte hain…",
        "squad_ready": "Ho gaya! Neeche “Make the squad” dabao: aapki preferences ke saath squad shuru hoga, aur dosto ko bhejne ke liye ek message milega.",
    },
    "hi": {
        "who": "क्या यह सिर्फ़ आपके लिए है, या दोस्तों के साथ स्क्वॉड बनाएँ?",
        "food": "क्या खाने का मन है? कोई डिश (बिरयानी, रोल, पिज़्ज़ा…) या मूड (तीखा, हल्का, कम्फ़र्ट फ़ूड) बता दीजिए।",
        "veg": "वेज या नॉन-वेज?",
        "squad_veg": "दोस्त जुड़कर अपना ख़ुद चुनेंगे। और आप: वेज या नॉन-वेज?",
        "budget": "आपका ज़्यादा से ज़्यादा बजट कितने रुपये है? डिलीवरी और टैक्स मिलाकर।",
        "squad_budget": "आपका अपना बजट कितने रुपये है? सिर्फ़ आपका हिस्सा, डिलीवरी और टैक्स मिलाकर (दोस्त अपना डालेंगे)।",
        "time": "कितने बजे तक चाहिए? जैसे रात 9:30 बजे, या लिखिए 'कोई जल्दी नहीं'।",
        "sorry": "माफ़ कीजिए, समझ नहीं आया।",
        "ready": "हो गया! चलिए, आपके बजट और समय के हिसाब से कार्ट देखते हैं…",
        "squad_ready": "हो गया! नीचे “Make the squad” दबाइए: आपकी पसंद के साथ स्क्वॉड शुरू होगा, और दोस्तों को भेजने के लिए एक मैसेज मिलेगा।",
    },
}


def clean_brief(brief: AssistantBrief) -> AssistantBrief:
    """Whatever filled the brief in (the AI or the rules), keep only values that make sense."""
    who = brief.who if brief.who in ("me", "squad") else None
    budget = brief.budget if brief.budget is not None and BUDGET_MIN <= brief.budget <= BUDGET_MAX else None
    by = brief.by if brief.by and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", brief.by) else None
    food = one_line(brief.food, 100)
    if food.lower() in FILLER_FOOD:  # "kuch spicy" -> food "kuch": the mood says it all
        food = ""
    return AssistantBrief(
        who=who,
        veg=brief.veg,
        mood=one_line(brief.mood, 60),
        food=food,
        budget=budget,
        by=by,
        no_deadline=bool(brief.no_deadline) and by is None,
    )


def one_line(text: Optional[str], limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def missing(brief: AssistantBrief) -> Optional[str]:
    """The next thing to ask about, or None when the brief is complete."""
    if brief.who is None:
        return "who"
    if not (brief.food or brief.mood):
        return "food"
    if brief.veg is None:
        return "veg"
    if brief.budget is None:
        return "budget"
    if brief.by is None and not brief.no_deadline:
        return "time"
    return None


def cravings_of(brief: AssistantBrief) -> str:
    """What the planner treats as this person's cravings (searched, and matched to dish names)."""
    return one_line(f"{brief.food} {brief.mood}", 100)


# --- Which language to answer in ----------------------------------------------------------

# Common Hindi words written in Latin letters. Short English look-alikes ("me", "do", "to") are left
# out on purpose: "me" in "200-200 me kuch spicy" means "in", not "just me".
HINGLISH_WORDS = {
    "bhai", "yaar", "hai", "hain", "kya", "kuch", "kuchh", "nahi", "nahin", "mujhe", "mera", "meri",
    "mere", "hum", "humko", "log", "baje", "bje", "tak", "chahiye", "chaiye", "karo", "karna", "aur",
    "sirf", "akela", "akele", "wala", "wali", "bhi", "dost", "dosto", "doston", "khana", "khaana",
    "jaldi", "abhi", "accha", "acha", "theek", "thik", "haan", "koi", "kitna", "sasta", "mann",
    "liye", "mein", "saath", "banao", "bas", "chalega", "ka", "ke", "ki", "ya", "halka", "teekha",
    "aap", "aapko", "aapke", "yeh", "kaise", "kaam", "hoon", "karta", "karte", "deta", "dete",
    "dekhte", "batao", "bata", "sahi", "mast", "pakka", "chalo", "matlab",
}
ENGLISH_WORDS = {
    "just", "only", "for", "the", "want", "something", "anything", "please", "with", "and", "my",
    "is", "it", "of", "to", "under", "make", "need", "some", "friends", "alone", "myself", "i",
    "we", "us", "our", "by", "no", "can", "you", "what", "who", "how", "where", "where's", "what's",
}


def detect_lang(text: str) -> Optional[str]:
    """ "hi" (Devanagari), "hinglish" (Hindi in Latin letters), "en", or None when the message
    doesn't tell (a number, "veg", a dish name): then the chat keeps its language."""
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    words = re.findall(r"[a-z']+", text.lower())
    hinglish = sum(word in HINGLISH_WORDS for word in words)
    if hinglish >= 2 or (hinglish == 1 and len(words) <= 3):
        return "hinglish"
    if any(word in ENGLISH_WORDS for word in words):
        return "en"
    return None


def pick_lang(text: str, previous: Optional[str], ai_says: Optional[str] = None) -> str:
    """The language of this message; if it doesn't tell, the chat's language so far; then the
    AI's guess (first message); else English."""
    for lang in (detect_lang(text), previous, ai_says):
        if lang in LANGS:
            return lang
    return "en"


# --- Numbers: the AI may only use numbers the user typed ------------------------------------

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def plain_digits(text: str) -> str:
    """Devanagari digits -> 0-9, and "1,500" -> "1500", so every check sees the same numbers."""
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", str(text or "").translate(DEVANAGARI_DIGITS))


def numbers_in(text: str) -> list[str]:
    return [n.lstrip("0") or "0" for n in re.findall(r"\d+", plain_digits(text))]  # "09" == "9"


def typed_numbers(messages: list[dict], known: AssistantBrief) -> set[str]:
    """Every number the user typed in this chat, plus what the brief already holds from earlier
    messages (they may have scrolled out of the last MAX_MESSAGES)."""
    found = {n for m in messages if m["role"] == "user" for n in numbers_in(m["text"])}
    if known.budget is not None:
        found.add(str(known.budget))
    if known.by:
        hour, minute = (int(part) for part in known.by.split(":"))
        found.update({str(hour), str(hour % 12 or 12), str(minute)})
    return found


def time_was_typed(hhmm: Optional[str], typed: set[str]) -> bool:
    """ "21:30" is fine if the user typed 9 (or 21) and 30. Not a time at all -> clean_brief drops it."""
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", hhmm or "")
    if match is None:
        return True
    hour, minute = int(match.group(1)), int(match.group(2))
    return (str(hour) in typed or str(hour % 12 or 12) in typed) and (minute == 0 or str(minute) in typed)


def keep_typed_numbers(brief: AssistantBrief, known: AssistantBrief, typed: set[str]) -> AssistantBrief:
    """A budget or time the AI filled in that the user never typed (a total it worked out, a time
    it guessed) is undone: the field keeps what we knew before, and the app asks if it's missing."""
    data = brief.model_dump()
    if brief.budget is not None and str(brief.budget) not in typed:
        data["budget"] = known.budget
    if brief.by and not time_was_typed(brief.by, typed):
        data["by"] = known.by
    return AssistantBrief(**data)


# The app does every action itself (after the user confirms), so an acknowledgement that says
# something is ordered, paid, checked, delivered or ready would promise what nobody did. Seen in
# a real run: "where's my order?" -> "Don't worry, we are just about to order your food."
ACTION_WORDS = re.compile(
    r"\b(order\w*|pay\w*|paid|deliver\w*|track\w*|check\w*|ready|on the way)\b"
    r"|ऑर्डर|पेमेंट|भुगतान|डिलीवर|तैयार"
)


def clean_ack(text: str, typed: set[str], lang: Optional[str] = None) -> str:
    """The AI's acknowledgement, keeping only sentences that ask nothing (the app asks the next
    question itself), use only numbers the user typed (no prices or totals from the AI) and claim
    no action. An acknowledgement in another language than the chat's is dropped whole."""
    kept = [
        sentence
        for sentence in re.split(r"(?<=[.!?।])\s+", one_line(text, 2000))
        if "?" not in sentence
        and all(n in typed for n in numbers_in(sentence))
        and not ACTION_WORDS.search(sentence.lower())
    ]
    ack = " ".join(kept)
    if lang and detect_lang(ack) not in (None, lang):
        return ""
    if len(ack) > MAX_ACK:
        ack = ack[:MAX_ACK].rsplit(" ", 1)[0] + "…"
    return ack


# --- What the app says next -------------------------------------------------------------------


def next_question(brief: AssistantBrief, lang: str) -> Optional[str]:
    """The ONE next question, in the user's language; None when the brief is complete. In a squad
    the diet and budget questions are about the user's OWN (friends set theirs in the lobby)."""
    asking = missing(brief)
    if asking is None:
        return None
    texts = TEXTS[lang]
    if asking in ("veg", "budget") and brief.who == "squad":
        return texts[f"squad_{asking}"]
    return texts[asking]


def turn_reply(brief: AssistantBrief, lang: str, ack: str = "", sorry: bool = False) -> str:
    """The reply after a message: the AI's acknowledgement (what survived the guards), then the one
    next question or our "ready" line, all in the user's language. Nothing understood and no
    acknowledgement -> "Sorry, I didn't get that." before the question (never the greeting again)."""
    texts = TEXTS[lang if lang in LANGS else "en"]
    question = next_question(brief, lang if lang in LANGS else "en")
    if question is None:
        question = texts["squad_ready"] if brief.who == "squad" else texts["ready"]
    elif sorry and not ack:
        ack = texts["sorry"]
    if ack and ack[-1] not in ".!।…":  # the AI sometimes leaves out the full stop
        ack += "।" if lang == "hi" else "."
    return f"{ack} {question}".strip()


def rules_reply(brief: AssistantBrief) -> str:
    """The chat's opening line (English: nobody has written anything yet)."""
    asking = missing(brief)
    if asking is None:
        return SQUAD_READY_REPLY if brief.who == "squad" else READY_REPLY
    return QUESTIONS[asking]


# --- Without AI: simple rules (English, Hinglish and Hindi) ------------------------------------
# Devanagari words are matched without \b: Python's \b doesn't see Hindi vowel signs as letters.

VEG_WORDS = re.compile(r"\b(pure veg|veg only|vegetarian|veggie|veg|shakahari)\b|शाकाहारी|वेज")
NONVEG_WORDS = re.compile(
    r"\b(non[- ]?veg|chicken|mutton|eggs?|anda|ande|fish|machli|meat|prawns?|keema)\b|नॉन[- ]?वेज|चिकन|मटन|अंड[ाे]|मछली"
)
SQUAD_WORDS = re.compile(
    r"\b(squad|friends|group|together|us|we|me and|and me|dost|dosto|doston|hum|humlog|log)\b"
    r"|दोस्त|हम लोग|हम सब|लोग|स्क्वॉड|ग्रुप"
)
ME_WORDS = re.compile(
    r"\b(myself|alone|solo|just me|only me|single|for me|akela|akele|akeli|mere liye|khud ke liye)\b"
    r"|अकेले|अकेला|अकेली|मेरे लिए|सिर्फ़ मैं|सिर्फ मैं"
)
NO_RUSH = re.compile(
    r"\b(no rush|anytime|any time|no deadline|whenever|no hurry|koi jaldi nahi|koi jaldi nahin|jaldi nahi|jaldi nahin|kabhi bhi)\b"
    r"|कोई जल्दी नहीं|जल्दी नहीं|कभी भी"
)
ANYTHING = re.compile(r"\b(anything|whatever|kuch bhi|kuchh bhi|jo bhi)\b|कुछ भी")
MOODS = ("spicy", "light", "healthy", "comfort", "sweet", "cheesy", "filling", "crispy", "hot", "cold")
MOOD_WORDS = {  # Hinglish / Hindi -> the English word the planner matches
    "teekha": "spicy", "tikha": "spicy", "teekhi": "spicy", "masaledar": "spicy", "chatpata": "spicy",
    "halka": "light", "meetha": "sweet", "तीखा": "spicy", "तीखी": "spicy", "मसालेदार": "spicy",
    "चटपटा": "spicy", "हल्का": "light", "मीठा": "sweet",
}
DISHES = re.compile(
    r"\b(biryani|pizza|rolls?|momos?|maggi|thali|chinese|noodles|burger|paneer|dosa|paratha|sandwich|shawarma|pasta|fried rice)\b"
)
HINDI_DISHES = {
    "बिरयानी": "biryani", "पिज़्ज़ा": "pizza", "पिज्जा": "pizza", "रोल": "rolls", "मोमो": "momos",
    "मैगी": "maggi", "थाली": "thali", "चाइनीज़": "chinese", "चाइनीज": "chinese", "नूडल्स": "noodles",
    "बर्गर": "burger", "पनीर": "paneer", "डोसा": "dosa", "पराठा": "paratha",
}
# Budgets people type: "₹200", "200 rs", "200 रुपये", "200-200" / "200 each" (per person, never
# multiplied), "under 200", "200 tak", "budget 200". Tried in this order; only ₹50-5000 counts.
BUDGET_PATTERNS = [
    re.compile(p)
    for p in (
        r"(?:₹|\brs\.?|\binr|\brupees?)\s*(\d{2,4})\b",
        r"(?<![\d:])(\d{2,4})\s*(?:₹|rs\b|rupees?\b|rupaye|rupay|bucks|रुपये|रुपए|रुपया)",
        r"(?<![\d:])(\d{2,4})\s*-\s*\1\b",
        r"(?<![\d:])(\d{2,4})\s*(?:each|per head|per person|har ek|harek|ek ka|प्रति व्यक्ति)",
        r"\b(?:under|below|upto|up to|within|max|maximum)\s*(\d{2,4})\b",
        r"(?<![\d:])(\d{2,4})\s*(?:se kam|ke andar|tak\b|से कम|के अंदर|तक)",
        r"\bbudget\D{0,12}?(\d{2,4})\b|(?<![\d:])(\d{2,4})\s*(?:ka|ki|ke|का|की|के)?\s*(?:budget|बजट)",
    )
]


def said_both_diets(text: str) -> bool:
    """ "veg + non-veg": a mixed group. Each friend picks their own diet in the lobby, so the rules
    leave veg empty and the app asks the user about THEIR diet."""
    words = plain_digits(text).lower()
    rest = NONVEG_WORDS.sub(" ", words)
    return rest != words and VEG_WORDS.search(rest) is not None


def find_budget(words: str, asking: bool) -> Optional[int]:
    for pattern in BUDGET_PATTERNS:
        for match in pattern.finditer(words):
            value = int(next(g for g in match.groups() if g))
            if BUDGET_MIN <= value <= BUDGET_MAX:
                return value
    if asking:  # we just asked for the budget: a bare number is the answer
        match = re.search(r"\b(\d{2,4})\b", words)
        return int(match.group(1)) if match else None
    return None


def dishes_named(words: str) -> list[str]:
    """Dish names in English (Hindi ones translated), so the planner can search for them."""
    found = [m.group(1) for m in DISHES.finditer(words)] + [en for hi, en in HINDI_DISHES.items() if hi in words]
    return list(dict.fromkeys(found))


def rules_turn(text: str, brief: AssistantBrief) -> AssistantBrief:
    """Fill the brief from one message with plain rules (no AI). Anything not understood is taken
    as the food when we were asking about food."""
    words = plain_digits(text).lower()
    asking = missing(brief)
    data = brief.model_dump()

    # Bare "me" means "just me" only in English ("200-200 me kuch spicy" is Hinglish for "in").
    english_me = re.search(r"\bme\b", words) and (detect_lang(text) == "en" or words.strip() == "me")
    if SQUAD_WORDS.search(words):
        data["who"] = "squad"
    elif ME_WORDS.search(words) or english_me:
        data["who"] = "me"
    if said_both_diets(words):
        pass  # a mixed group: friends pick their own; the app asks the user about theirs
    elif NONVEG_WORDS.search(words):
        data["veg"] = False
    elif VEG_WORDS.search(words):
        data["veg"] = True

    budget = find_budget(words, asking == "budget")
    if budget:
        data["budget"] = budget

    if NO_RUSH.search(words):
        data["no_deadline"], data["by"] = True, None
    else:
        hhmm = parse_time(words, expecting=asking == "time")
        if hhmm:
            data["by"], data["no_deadline"] = hhmm, False

    moods = [m for m in MOODS if m in words] + [en for word, en in MOOD_WORDS.items() if word in words]
    if moods:
        data["mood"] = ", ".join(dict.fromkeys(moods))
    dishes = dishes_named(words)
    if asking == "food":  # the whole answer is the food ("something spicy, maybe momos")
        if ANYTHING.search(words) and not dishes:
            data["food"] = "anything"
        elif dishes and re.search(r"[\u0900-\u097F]", words):
            data["food"] = ", ".join(dishes)  # "पनीर टिक्का" -> "paneer": the menus are in English
        else:
            data["food"] = one_line(re.sub(r"[^a-z\u0900-\u097F ]", " ", words), 100)
    elif not (data["food"] or data["mood"]):
        if dishes:
            data["food"] = ", ".join(dishes)
        elif ANYTHING.search(words):
            data["food"] = "anything"
    return clean_brief(AssistantBrief(**data))


def parse_time(words: str, expecting: bool) -> Optional[str]:
    """"9:30 pm", "by 9", "21:00", "9 baje", "10 बजे" -> "HH:MM". A bare hour (1-11) without am/pm
    means the evening (students order dinner) unless it says morning ("subah"); "by 9" counts only
    with "by" or when we just asked for the time."""
    words = plain_digits(words)
    baje = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(?:baje|bje|बजे)", words)
    if baje:
        hour, minute = int(baje.group(1)), int(baje.group(2) or 0)
        if 1 <= hour <= 11 and not re.search(r"subah|सुबह|morning", words):
            hour += 12
        elif hour == 12 and re.search(r"raat|रात|night", words):
            hour = 0
        return f"{hour:02d}:{minute:02d}" if hour <= 23 and minute <= 59 else None
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", words) or re.search(r"\b(\d{1,2}):(\d{2})\b()", words)
    if match is None and (expecting or "by " in words):
        match = re.search(r"\bby\s+(\d{1,2})()()\b", words) or (re.search(r"\b(\d{1,2})()()\b", words) if expecting else None)
    if match is None:
        return None
    hour, minute, half = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if half == "pm" and hour < 12:
        hour += 12
    elif half == "am" and hour == 12:
        hour = 0
    elif not half and 1 <= hour <= 11 and not match.group(2):
        hour += 12  # "by 9" = 9 PM
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


# --- A per-person limit on AI messages (memory only; resets when the server restarts) --------

_turns: dict[int, deque] = defaultdict(deque)


def ai_turn_allowed(user_id: int) -> bool:
    """At most AI_TURNS_PER_HOUR AI messages per person per hour (real time, like the TomTom caps)."""
    now = time.monotonic()
    turns = _turns[user_id]
    while turns and now - turns[0] > 3600:
        turns.popleft()
    if len(turns) >= AI_TURNS_PER_HOUR:
        return False
    turns.append(now)
    return True
