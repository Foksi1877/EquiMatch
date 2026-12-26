from fastapi import FastAPI, Request, Depends, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db
from models import Stable, Review
from ml.recommender import recommend_stables

app = FastAPI(title="EquiMatch")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.get("/")
async def home(
        request: Request,
        db: Session = Depends(get_db),
        ai_query: str = "",
        has_board: bool = False,
        warm_wash: bool = False,
        summer_wash: bool = False,
        arena: bool = False,
        levalds: bool = False,
        vet: bool = False,
        solarium: bool = False
):
    ai_scores = {}

    if ai_query and ai_query.strip():
        all_stables = db.query(Stable).all()
        ai_results = recommend_stables(all_stables, ai_query, top_k=6)
        stables = [item["stable"] for item in ai_results]
        ai_scores = {
            item["stable"].id: {
                "score": item["score"],
                "reasons": item["reasons"]
            }
            for item in ai_results
        }
    else:
        query = db.query(Stable)

        if has_board:
            query = query.filter(
                (Stable.price_board > 0) | (Stable.description.ilike("%постой есть%"))
            )
        if warm_wash:
            query = query.filter(Stable.has_warm_wash == True)
        if summer_wash:
            query = query.filter(Stable.has_summer_wash == True)
        if arena:
            query = query.filter(Stable.has_indoor_arena == True)
        if levalds:
            query = query.filter(Stable.has_levalds == True)
        if vet:
            query = query.filter(Stable.has_vet == True)
        if solarium:
            query = query.filter(Stable.has_solarium == True)

        stables = query.all()

    stables_json = [
        {
            "id": s.id,
            "name": s.name,
            "lat": s.lat,
            "lon": s.lon,
            "price_board": s.price_board,
            "price_training": s.price_training
        }
        for s in stables
    ]

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "stables": stables,
            "stables_json": stables_json,
            "ai_query": ai_query,
            "ai_scores": ai_scores,
            "filters": {
                "has_board": has_board,
                "warm_wash": warm_wash,
                "summer_wash": summer_wash,
                "arena": arena,
                "levalds": levalds,
                "vet": vet,
                "solarium": solarium
            }
        }
    )


@app.get("/stable/{stable_id}")
async def stable_detail(request: Request, stable_id: int, db: Session = Depends(get_db)):
    stable = db.query(Stable).filter(Stable.id == stable_id).first()
    if not stable:
        return templates.TemplateResponse(request, "index.html", {"stables": [], "error": "Конюшня не найдена"})

    avg_rating = db.query(func.avg(Review.rating)).filter(Review.stable_id == stable_id).scalar()
    avg_rating = round(avg_rating, 1) if avg_rating else 0

    return templates.TemplateResponse(
        request=request,
        name="stable.html",
        context={"stable": stable, "reviews": stable.reviews, "avg_rating": avg_rating}
    )


@app.post("/stable/{stable_id}/review")
async def add_review(
        stable_id: int,
        author: str = Form(...),
        text: str = Form(...),
        rating: int = Form(...),
        db: Session = Depends(get_db)
):
    new_review = Review(stable_id=stable_id, author=author, text=text, rating=rating)
    db.add(new_review)
    db.commit()

    return RedirectResponse(url=f"/stable/{stable_id}", status_code=303)
