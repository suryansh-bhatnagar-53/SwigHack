"""Apka AI natural chat (19 Dec): the AI only acknowledges and fills the brief; the APP asks the one
next question in the user's language (English, Hinglish, Hindi); a budget or time the AI fills in
must use numbers the user typed (no AI money maths); the chat never writes anything; a squad brief
hands off to the normal lobby, and the page shows a message to send to friends
(frontend/src/lib/apkaTexts.js, run with Node like tests/test_photos.py does).
Mock mode, no network, no real LLM (a fake when a test needs "AI")."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.main import app
from app.schemas import AssistantBrief
from app.services import apka_ai, clock
from app.services.ai_mediator import CHAT_SYSTEM, ChatTurn, get_mediator
from app.services.campus import get_campus

ROOT = Path(__file__).resolve().parents[2]
APKA_TEXTS = ROOT / "frontend" / "src" / "lib" / "apkaTexts.js"
GATE = next(s for s in get_campus().spots if s.id == "main-gate")
WHERE = {"delivery_lat": GATE.lat, "delivery_lng": GATE.lng}

HINGLISH_SQUAD = "bhai 4 log hain, 200-200 me kuch spicy, 9 baje tak gate band"
ENGLISH_SQUAD = "Start a squad for 4, under ₹200 each, veg + non-veg, by 9 PM gate"
HINDI_SOLO = "मुझे अकेले के लिए पनीर चाहिए, २०० रुपये तक, १० बजे तक"


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")  # Momo Lab is open (as in tests/test_apka_ai.py)
    apka_ai._turns.clear()  # the per-person AI limit counts across tests otherwise
    yield frozen_clock
    apka_ai._turns.clear()


@pytest.fixture
def with_ai(fake_ai):
    def plug(*turns, fail=None):
        ai = fake_ai(fail=fail)
        ai.chats = list(turns)
        app.dependency_overrides[get_mediator] = lambda: ai
        return ai

    yield plug
    app.dependency_overrides.pop(get_mediator, None)


def say(client, headers, text, brief=None, lang=None, history=()):
    messages = [*history, {"role": "user", "text": text}]
    body = {"messages": messages, "brief": brief or {}, "lang": lang}
    answer = client.post("/api/assistant/chat", json=body, headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def brief_of(**fields) -> AssistantBrief:
    return AssistantBrief(**fields)


# --- 1. The AI may only use numbers the user typed ------------------------------------------------


def test_an_ai_total_the_user_never_typed_is_dropped(client, login, with_ai):
    """Seen in a real Gemini run: "4 log, 200-200" became budget 800 ("four of you under 800 total")."""
    with_ai(ChatTurn(reply="Got it, four of you under 800 total! Do you want vegetarian, or is non-veg cool too?",
                     who="squad", mood="spicy", food="something spicy", budget=800, by="21:00"))
    answer = say(client, login("riya"), HINGLISH_SQUAD)
    assert answer["by_ai"] is True
    assert answer["brief"]["budget"] is None  # 800 was never typed: the app asks instead
    assert answer["brief"]["by"] == "21:00" and answer["brief"]["who"] == "squad"  # "9" was typed
    assert "800" not in answer["reply"] and answer["reply"].count("?") == 1
    assert answer["lang"] == "hinglish"
    assert answer["reply"] == apka_ai.TEXTS["hinglish"]["squad_veg"]  # both AI sentences dropped


def test_typed_numbers_count_in_devanagari_too(client, login, with_ai):
    with_ai(ChatTurn(reply="ठीक है, पनीर!", lang="hi", who="me", food="paneer", budget=200, by="22:00"))
    answer = say(client, login("riya"), HINDI_SOLO)
    assert answer["brief"]["budget"] == 200 and answer["brief"]["by"] == "22:00"
    assert answer["lang"] == "hi"
    assert answer["reply"] == "ठीक है, पनीर! " + apka_ai.TEXTS["hi"]["veg"]


def test_an_ai_time_or_budget_change_the_user_never_typed_is_undone(client, login, with_ai):
    known = {"who": "me", "food": "biryani", "budget": 250, "by": "21:00"}
    with_ai(ChatTurn(reply="Sure.", budget=275, by="22:30", veg=True))
    answer = say(client, login("riya"), "veg please", brief=known)
    assert answer["brief"]["budget"] == 250 and answer["brief"]["by"] == "21:00"  # kept what we knew
    assert answer["brief"]["veg"] is True


@pytest.mark.parametrize(
    ("ack", "typed", "kept"),
    [
        ("Nice, spicy it is!", set(), "Nice, spicy it is!"),
        ("Sorted, ₹349 total!", {"200"}, ""),  # a price the AI made up
        ("Squad of 4 at ₹200 each, done!", {"4", "200"}, "Squad of 4 at ₹200 each, done!"),
        ("Kya baat! Kitne log hain?", set(), "Kya baat!"),  # the app asks, not the AI
        ("बढ़िया, २०० में हो जाएगा।", {"200"}, "बढ़िया, २०० में हो जाएगा।"),
    ],
)
def test_the_acknowledgement_keeps_only_safe_sentences(ack, typed, kept):
    assert apka_ai.clean_ack(ack, typed) == kept


# Real Gemini acknowledgements from the after-run (19 Dec), with what the user typed and the chat's language.
@pytest.mark.parametrize(
    ("ack", "typed", "lang", "kept"),
    [
        ("Don't worry, we are just about to order your food.", set(), "en", ""),  # to "where's my order?"
        ("Let's check who is ready for food.", set(), "en", ""),  # to "who's ready? and what's my share?"
        ("Squad ready for 4 under 200 by 9.", {"4", "200", "9"}, "en", ""),  # no squad exists yet
        ("बिलकुल, आपके लिए पनीर ऑर्डर करते हैं।", {"200", "10"}, "hi", ""),  # nothing is ordered
        ("Main aapko bata deta hoon yeh app kaise kaam karta hai", set(), "en", ""),  # Hinglish, English chat
        ("Sahi hai, squad ke liye spicy khana dekhte hain", {"4", "200", "9"}, "hinglish",
         "Sahi hai, squad ke liye spicy khana dekhte hain"),
        ("Got it, budget 150 by 9.", {"150", "9"}, "en", "Got it, budget 150 by 9."),
    ],
)
def test_acknowledgements_that_claim_an_action_or_switch_language_are_dropped(ack, typed, lang, kept):
    assert apka_ai.clean_ack(ack, typed, lang) == kept


def test_a_dropped_promise_leaves_sorry_and_the_question(client, login, with_ai):
    with_ai(ChatTurn(reply="Don't worry, we are just about to order your food.", lang="en"))
    answer = say(client, login("riya"), "where's my order?")
    assert answer["reply"] == apka_ai.TEXTS["en"]["sorry"] + " " + apka_ai.TEXTS["en"]["who"]


def test_an_acknowledgement_gets_its_full_stop_and_kuch_is_not_a_food(client, login, with_ai):
    with_ai(ChatTurn(reply="Sahi hai, squad ke liye spicy khana dekhte hain", lang="hinglish",
                     who="squad", food="kuch", mood="spicy", budget=200, by="21:00"))
    answer = say(client, login("riya"), HINGLISH_SQUAD)
    assert answer["reply"] == "Sahi hai, squad ke liye spicy khana dekhte hain. " + apka_ai.TEXTS["hinglish"]["squad_veg"]
    assert answer["brief"]["food"] == "" and answer["brief"]["mood"] == "spicy"


def test_the_prompt_says_budgets_are_per_person_and_never_multiplied():
    assert '"200 each", "200-200" and "200 per head" all mean 200' in CHAT_SYSTEM
    assert "Never add, multiply" in CHAT_SYSTEM
    assert "never ask one" in CHAT_SYSTEM
    assert "never say that\n  anything is ordered, paid, checked, ready or on its way" in CHAT_SYSTEM


# --- 2. The app asks the one next question, in the user's language -------------------------------


def test_english_questions_are_unchanged_and_the_greeting_is_only_in_the_opening():
    for field in ("food", "veg", "budget", "time"):
        assert apka_ai.TEXTS["en"][field] == apka_ai.QUESTIONS[field]
    assert apka_ai.QUESTIONS["who"].endswith(apka_ai.TEXTS["en"]["who"])
    for lang in apka_ai.LANGS:
        assert set(apka_ai.TEXTS[lang]) == set(apka_ai.TEXTS["en"])
        assert "Apka AI" not in apka_ai.TEXTS[lang]["who"]


def test_the_ai_acknowledges_and_the_app_asks_one_question(client, login, with_ai):
    with_ai(ChatTurn(reply="Biryani, great choice! Veg or non-veg? And your budget?", who="me", food="biryani"))
    answer = say(client, login("riya"), "just me, biryani")
    assert answer["reply"] == "Biryani, great choice! " + apka_ai.QUESTIONS["veg"]
    assert answer["reply"].count("?") == 1


# --- 3. Greeting once; the language follows the user; Hinglish and Hindi rules ------------------


def test_the_greeting_is_said_once_and_unclear_messages_get_sorry(client, login):
    me = login("riya")
    opening = client.post("/api/assistant/chat", json={"messages": []}, headers=me).json()
    assert opening["reply"] == apka_ai.QUESTIONS["who"]
    answer = say(client, me, "what's open that makes my gate time?")
    assert answer["reply"] == "Sorry, I didn't get that. " + apka_ai.TEXTS["en"]["who"]
    assert "Apka AI" not in answer["reply"] and answer["by_ai"] is False


def test_the_language_follows_the_user(client, login):
    me = login("riya")
    first = say(client, me, HINGLISH_SQUAD)
    assert first["lang"] == "hinglish" and first["reply"] == apka_ai.TEXTS["hinglish"]["squad_veg"]
    neutral = say(client, me, "veg", brief=first["brief"], lang=first["lang"])  # "veg" doesn't tell
    assert neutral["lang"] == "hinglish" and neutral["reply"] == apka_ai.TEXTS["hinglish"]["squad_ready"]
    english = say(client, me, "something light please", brief=neutral["brief"], lang=neutral["lang"])
    assert english["lang"] == "en"
    hindi = say(client, me, "रात 9 बजे तक", brief=english["brief"], lang=english["lang"])
    assert hindi["lang"] == "hi"


def test_without_ai_after_a_failure_it_still_answers_in_hinglish(client, login, with_ai):
    with_ai(fail="chat")
    answer = say(client, login("riya"), HINGLISH_SQUAD)
    assert answer["by_ai"] is False and "couldn't answer" in answer["note"]
    assert answer["lang"] == "hinglish" and answer["brief"]["budget"] == 200


@pytest.mark.parametrize(
    ("text", "before", "expected"),
    [
        (HINGLISH_SQUAD, {}, {"who": "squad", "budget": 200, "by": "21:00", "mood": "spicy", "veg": None}),
        (ENGLISH_SQUAD, {}, {"who": "squad", "budget": 200, "by": "21:00", "veg": None}),  # mixed: ask mine
        (HINDI_SOLO, {}, {"who": "me", "food": "paneer", "budget": 200, "by": "22:00"}),
        ("something under ₹150 by 9", {}, {"budget": 150, "by": "21:00", "who": None}),
        ("just me", {}, {"who": "me"}),
        ("me", {}, {"who": "me"}),
        ("split this pizza between me and Riya", {}, {"who": "squad"}),
        ("200-200 me kuch spicy", {}, {"who": None, "budget": 200}),  # Hinglish "me" = "in"
        ("200 per head", {}, {"budget": 200}),
        ("200 each", {}, {"budget": 200}),
        ("subah 9 baje", {}, {"by": "09:00"}),
        ("koi jaldi nahi", {}, {"no_deadline": True}),
        ("कोई जल्दी नहीं", {}, {"no_deadline": True}),
        ("kuch bhi", {"who": "me"}, {"food": "anything"}),
        ("कुछ भी", {"who": "me"}, {"food": "anything"}),
        ("बिरयानी", {"who": "me"}, {"food": "biryani"}),
        ("teekha kuch", {"who": "me"}, {"mood": "spicy"}),
        ("non veg", {"who": "me", "food": "rolls"}, {"veg": False}),
        ("नॉन-वेज", {"who": "me", "food": "rolls"}, {"veg": False}),
        ("वेज", {"who": "me", "food": "rolls"}, {"veg": True}),
    ],
)
def test_the_rules_understand_english_hinglish_and_hindi(text, before, expected):
    brief = apka_ai.rules_turn(text, brief_of(**before)).model_dump()
    assert {key: brief[key] for key in expected} == expected, text


@pytest.mark.parametrize(
    ("text", "lang"),
    [("just me", "en"), ("something spicy, maybe momos", "en"), ("non veg", None), ("250", None),
     (HINGLISH_SQUAD, "hinglish"), ("koi jaldi nahi", "hinglish"), (HINDI_SOLO, "hi"), ("Biryani", None)],
)
def test_language_detection(text, lang):
    assert apka_ai.detect_lang(text) == lang


def test_a_mixed_squad_is_asked_about_my_own_diet(client, login):
    me = login("riya")
    first = say(client, me, ENGLISH_SQUAD)
    assert first["brief"]["veg"] is None and first["reply"] == apka_ai.QUESTIONS["food"]
    second = say(client, me, "biryani", brief=first["brief"], lang=first["lang"])
    assert second["reply"] == apka_ai.TEXTS["en"]["squad_veg"]


# --- 4. A good acknowledgement stays when the brief completes ------------------------------------


def test_a_good_acknowledgement_stays_with_the_ready_line_in_the_users_language(client, login, with_ai):
    complete = {"who": "me", "veg": False, "food": "momos", "mood": "spicy", "budget": 300, "by": "20:30"}
    with_ai(ChatTurn(reply="Mast, spicy momos pakka!", **complete))
    answer = say(client, login("riya"), "bhai sirf mere liye spicy momos, non veg, 300 tak, 8:30 pm tak chahiye")
    assert answer["ready"] and answer["lang"] == "hinglish"
    assert answer["reply"] == "Mast, spicy momos pakka! " + apka_ai.TEXTS["hinglish"]["ready"]


def test_an_english_acknowledgement_stays_too(client, login, with_ai):
    complete = {"who": "me", "veg": False, "food": "momos", "mood": "spicy", "budget": 300, "by": "20:30"}
    with_ai(ChatTurn(reply="Spicy momos, coming right up!", **complete))
    answer = say(client, login("riya"), "just me, spicy momos, non veg, 300, by 8:30 pm")
    assert answer["reply"] == "Spicy momos, coming right up! " + apka_ai.READY_REPLY


# --- 5. Squad hand-off: the chat writes nothing; the page's existing calls make the lobby -----------


def snapshot() -> dict:
    """Every cart, member (incl. preferences), item and order, to prove a request changed nothing."""
    from sqlmodel import Session, select

    from app.db import engine
    from app.models import Cart, CartItem, CartMember, Order

    with Session(engine) as session:
        return {
            model.__name__: sorted(json.dumps(row.model_dump(), sort_keys=True, default=str) for row in session.exec(select(model)))
            for model in (Cart, CartMember, CartItem, Order)
        }


def test_the_chat_writes_nothing_and_the_squad_hand_off_uses_the_lobby_calls(client, login, with_ai):
    me = login("riya")
    before = snapshot()
    brief, lang = {}, None
    for text in (HINGLISH_SQUAD, "biryani", "non veg"):  # without AI: squad, food, my diet
        answer = say(client, me, text, brief=brief, lang=lang)
        brief, lang = answer["brief"], answer["lang"]
    assert answer["ready"] and answer["reply"] == apka_ai.TEXTS["hinglish"]["squad_ready"]
    with_ai(ChatTurn(reply="Theek hai!", who="squad"))
    say(client, me, "squad hi theek hai", brief=brief, lang=lang)
    assert snapshot() == before  # /chat never creates or changes anything

    # "Make the squad" on the page: the same two calls the lobby screen uses (nothing new).
    lobby = client.post("/api/carts/lobby", json={"delivery_label": GATE.name, "delivery_spot_id": GATE.id, **WHERE,
                                                  "need_by": "custom", "by": brief["by"], "label": "Apka AI time"}, headers=me)
    assert lobby.status_code == 201, lobby.text
    view = client.patch(f"/api/carts/{lobby.json()['code']}/prefs", headers=me,
                        json={"budget": brief["budget"], "diet": "nonveg", "cravings": apka_ai.cravings_of(AssistantBrief(**brief))}).json()
    # What the invite message is made of, all from the server: code, spot, the deadline's label.
    assert view["status"] == "lobby" and view["code"] and view["delivery_label"] == GATE.name
    assert view["group_deadline"]["deadline"]["due_label"] == "9:00 PM"
    assert view["lobby"]["ready_count"] == 1 and view["lobby"]["my_prefs"]["budget"] == 200


def test_the_chat_prompt_has_no_names_or_restaurant_data_even_in_a_squad(client, login, with_ai):
    riya, arjun = login("riya"), login("arjun")
    code = client.post("/api/carts/lobby", json={"delivery_label": GATE.name, "delivery_spot_id": GATE.id, **WHERE},
                       headers=riya).json()["code"]
    client.post(f"/api/carts/{code}/join", json={}, headers=arjun)
    ai = with_ai(ChatTurn(reply="Okay!", who="squad"))
    say(client, riya, "squad with my friends")
    messages, known = ai.chats_seen[0]
    sent = json.dumps([messages, known])
    assert "Arjun" not in sent and "Riya" not in sent and code not in sent
    assert set(known) == set(AssistantBrief().model_dump())


def run_node(script: str) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node isn't installed (the frontend needs it anyway)")
    run = subprocess.run([node, "--input-type=module", "-e", script, APKA_TEXTS.as_uri()],
                         capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    return json.loads(run.stdout)


INVITE_SCRIPT = """
const t = await import(process.argv[1]);
const squad = { code: "K7QX2M", link: "http://localhost:5173/join/K7QX2M", spot: "Main Gate", due: "9:00 PM" };
const out = { chips: t.CHIPS, next: t.NEXT_STEP, made: t.SQUAD_MADE, with: {}, without: {} };
for (const lang of t.LANGS) {
  out.with[lang] = t.inviteMessage(lang, squad);
  out.without[lang] = t.inviteMessage(lang, { ...squad, due: null });
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def texts():
    return run_node(INVITE_SCRIPT)


def test_the_invite_message_holds_the_code_link_spot_and_time_in_every_language(texts):
    for lang in apka_ai.LANGS:
        message = texts["with"][lang]
        for part in ("K7QX2M", "http://localhost:5173/join/K7QX2M", "Main Gate", "9:00 PM"):
            assert part in message, (lang, part)
        assert "9:00 PM" not in texts["without"][lang] and "K7QX2M" in texts["without"][lang]
        assert "Plan our order" in texts["next"][lang] and "2" in texts["next"][lang]
        assert texts["made"][lang]
    assert "kholo" in texts["with"]["hinglish"] and "लिंक" in texts["with"]["hi"]


def test_every_quick_reply_is_understood_and_never_switches_the_language(texts):
    """The page's tappable answers (per language) must fill the field being asked about."""
    asked_with = {
        "who": {},
        "food": {"who": "me"},
        "veg": {"who": "me", "food": "rolls"},
        "budget": {"who": "me", "food": "rolls", "veg": False},
        "time": {"who": "me", "food": "rolls", "veg": False, "budget": 200},
    }
    for lang, chips in texts["chips"].items():
        for field, answers in chips.items():
            before = brief_of(**asked_with[field])
            assert apka_ai.missing(before) == field
            for chip in answers:
                after = apka_ai.rules_turn(chip, before)
                assert apka_ai.missing(after) != field, (lang, chip)
                assert apka_ai.detect_lang(chip) in (lang, None), (lang, chip)
        who = [apka_ai.rules_turn(chip, brief_of()).who for chip in chips["who"]]
        veg = [apka_ai.rules_turn(chip, brief_of(**asked_with["veg"])).veg for chip in chips["veg"]]
        assert who == ["me", "squad"] and veg == [True, False], lang


# --- 6. Solo carts are worded for one person ---------------------------------------------------------


def test_solo_carts_say_your_not_each_persons(client, login):
    brief = {"who": "me", "veg": False, "food": "momos", "mood": "spicy", "budget": 300, "by": "20:30"}
    carts = client.post("/api/assistant/carts", json={"brief": brief, **WHERE, "exclude": []}, headers=login("arjun")).json()
    assert carts["planned_by"] == "fallback" and carts["options"]
    for option in carts["options"]:
        assert option["why"] == apka_ai.SOLO_FALLBACK_WHY and "Each person" not in option["why"]
