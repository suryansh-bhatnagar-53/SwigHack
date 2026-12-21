"""Squad chat (21 Dec): posting a message. Reading rides on the cart poll (GET /api/carts/mine
?chat=CODE&after=ID, routes/carts.py), so there is no extra request every 2.5 s.

    POST /api/carts/{code}/messages   {kind: "text", text} or {kind: "quick", quick: "im_in"}
                                      members only (403 not_member, also for people who left);
                                      409 chat_closed; 422 empty_message / message_too_long / bad_quick;
                                      429 too_fast (1 a second) / too_many_messages (60 an hour)

The rules are in services/squad_chat.py. The app's own lines ("Riya joined") are written by the
routes that do those things. The AI never reads this chat.
"""
from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import User
from ..schemas import ChatMessageView, PostMessageRequest
from ..services import cart_logic as rules
from ..services import clock, squad_chat
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["squad chat"])


@router.post("/carts/{code}/messages", response_model=ChatMessageView, status_code=201)
def post_message(
    code: str,
    body: PostMessageRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    now = clock.now()
    cart = rules.get_cart(session, code)
    rules.require_member(session, cart, user)  # people who left have no member row any more
    problem = squad_chat.post_problem(session, cart, now)
    if problem:
        raise problem
    message = squad_chat.make_message(cart, user.id, body, now)  # checks the text or quick reply
    problem = squad_chat.rate_problem(session, user.id, now)
    if problem:
        raise problem
    session.add(message)
    session.commit()
    session.refresh(message)
    return squad_chat.line(message, user.id, {user.id: user.name})
