import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _build_stable_document(s) -> str:
    parts = [
        s.name or "",
        s.address or "",
        s.discipline or "",
        s.description or "",
    ]

    if s.has_indoor_arena:
        parts.append("крытый манеж грунт тренировка в любую погоду зимой")
    if s.has_warm_wash:
        parts.append("теплая мойка горячая вода душ для лошади")
    if s.has_summer_wash:
        parts.append("летняя мойка улица")
    if s.has_levalds:
        parts.append("левады выгул пастбище гулять")
    if s.has_solarium:
        parts.append("солярий сушка реабилитация")
    if s.has_vet:
        parts.append("ветврач ветеринар ветконтроль врач")
    if s.has_summer_stables:
        parts.append("летники летние денники")

    if getattr(s, "reviews", None):
        for r in s.reviews:
            parts.append(r.text or "")

    return " ".join(parts).lower()


def _extract_constraints(query: str) -> dict:
    q = query.lower()
    constraints = {
        "max_price": None,
        "cheap": any(w in q for w in ["недорог", "не дорог", "дешев", "дёшев", "бюджетн", "эконом"]),
        "is_training": any(w in q for w in ["тренировк", "занят", "разов", "покататься", "прокат", "урок"]),
        "is_board": any(w in q for w in ["постой", "денник", "аренда денника", "содержан", "поставить лошадь"]),
        "pro_sport": any(w in q for w in ["проф", "спорт", "соревнован", "старт", "разряд", "турнир", "еврогрунт"]),
        "want_konkur": "конкур" in q,
        "want_dressage": "выездк" in q,
        "want_eventing": "троебор" in q,
        "want_prokat": any(w in q for w in ["прокат", "покататься", "прогулк", "новичок", "с нуля"]),
        "need_arena": "манеж" in q,
        "need_warm_wash": any(w in q for w in ["тепл", "тёпл"]) and "мойк" in q,
        "need_solarium": "соляр" in q,
        "need_vet": any(w in q for w in ["ветврач", "ветеринар", "врач"]),
        "need_levalds": any(w in q for w in ["левад", "выгул"]),
        "direction": None,
    }

    if any(w in q for w in ["юг", "южн", "юзао", "юао", "ювао"]):
        constraints["direction"] = "south"
    elif any(w in q for w in ["север", "северн", "сао", "свао", "сзао"]):
        constraints["direction"] = "north"
    elif any(w in q for w in ["запад", "западн", "зао"]):
        constraints["direction"] = "west"
    elif any(w in q for w in ["восток", "восточн", "вао"]):
        constraints["direction"] = "east"

    price_match = re.search(r"(?:до|бюджет|около|не дороже)?\s*(\d[\d\s]{2,6})\s*(к|тыс|руб|₽)?", q)
    if price_match:
        raw_num = int(price_match.group(1).replace(" ", ""))
        suffix = price_match.group(2) or ""
        if suffix.startswith("к") or suffix.startswith("тыс") or raw_num < 150:
            raw_num *= 1000
        constraints["max_price"] = raw_num

    return constraints


def recommend_stables(stables: list, user_query: str, top_k: int = 6) -> list:
    if not stables or not user_query.strip():
        return []

    constraints = _extract_constraints(user_query)
    docs = [_build_stable_document(s) for s in stables]

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), analyzer="char_wb", min_df=1)
    tfidf_matrix = vectorizer.fit_transform(docs + [user_query.lower()])
    similarities = cosine_similarity(tfidf_matrix[-1], tfidf_matrix[:-1]).flatten()

    results = []
    for idx, s in enumerate(stables):
        base_score = float(similarities[idx])
        bonus = 0.0
        reasons = []

        disc = (s.discipline or "").lower()
        desc = (s.description or "").lower()

        if constraints["is_board"]:
            has_board_in_club = (s.price_board > 0) or ("постой есть" in desc)
            if has_board_in_club:
                bonus += 0.25
                if s.price_board > 0 and not constraints["max_price"]:
                    reasons.append(f"Постой {s.price_board} ₽/мес")
                elif s.price_board == 0:
                    reasons.append("Постой (цена по запросу)")
            else:
                bonus -= 0.45

        if constraints["want_konkur"]:
            if "конкур" in disc:
                bonus += 0.25
                reasons.append("Специализация: конкур")
            else:
                bonus -= 0.25

        if constraints["want_dressage"]:
            if "выездк" in disc:
                bonus += 0.25
                reasons.append("Специализация: выездка")
            else:
                bonus -= 0.25

        if constraints["want_eventing"]:
            if "троебор" in disc:
                bonus += 0.25
                reasons.append("Специализация: троеборье")
            else:
                bonus -= 0.25

        if constraints["pro_sport"]:
            is_pro_venue = any(w in desc for w in ["соревнован", "старт", "еврогрунт", "турнир", "сильный спорт", "высокого уровня", "европейского"])
            if is_pro_venue or (s.has_indoor_arena and s.has_solarium):
                bonus += 0.25
                reasons.append("Спортивная база / старты")
            if disc == "прокат" or not s.has_indoor_arena:
                bonus -= 0.30

        if constraints["want_prokat"] and not constraints["pro_sport"]:
            if "прокат" in disc or "прогулк" in desc:
                bonus += 0.20
                reasons.append("Есть прокат / прогулки")

        if constraints["direction"] == "south" and s.lat:
            if s.lat < 55.70:
                bonus += 0.22
                reasons.append("Южное направление")
            else:
                bonus -= 0.15
        elif constraints["direction"] == "north" and s.lat:
            if s.lat > 55.80:
                bonus += 0.22
                reasons.append("Северное направление")
            else:
                bonus -= 0.15
        elif constraints["direction"] == "west" and s.lon:
            if s.lon < 37.50:
                bonus += 0.22
                reasons.append("Западное направление")
            else:
                bonus -= 0.15
        elif constraints["direction"] == "east" and s.lon:
            if s.lon > 37.75:
                bonus += 0.22
                reasons.append("Восточное направление")
            else:
                bonus -= 0.15

        if constraints["need_arena"]:
            if s.has_indoor_arena:
                bonus += 0.20
                reasons.append("Есть крытый манеж")
            else:
                bonus -= 0.15

        if constraints["need_warm_wash"]:
            if s.has_warm_wash:
                bonus += 0.18
                reasons.append("Есть тёплая мойка")
            else:
                bonus -= 0.12

        if constraints["need_solarium"]:
            if s.has_solarium:
                bonus += 0.18
                reasons.append("Есть солярий")
            else:
                bonus -= 0.12

        if constraints["need_vet"]:
            if s.has_vet:
                bonus += 0.18
                reasons.append("Есть штатный ветврач")
            else:
                bonus -= 0.12

        if constraints["need_levalds"]:
            if s.has_levalds:
                bonus += 0.15
                reasons.append("Есть левады")
            else:
                bonus -= 0.10

        if constraints["cheap"]:
            if constraints["is_training"] and s.price_training > 0:
                if s.price_training <= 3500:
                    bonus += 0.20
                    reasons.append(f"Доступная тренировка ({s.price_training} ₽)")
                elif s.price_training >= 5000:
                    bonus -= 0.15
            elif s.price_board > 0:
                if s.price_board <= 35000:
                    bonus += 0.20
                    reasons.append(f"Доступный постой ({s.price_board} ₽)")

        max_p = constraints["max_price"]
        if max_p:
            target_price = 0
            label = ""
            if constraints["is_training"] or (max_p <= 10000 and s.price_training > 0):
                target_price = s.price_training
                label = f"Тренировка {s.price_training} ₽ (в бюджете)"
            elif s.price_board > 0:
                target_price = s.price_board
                label = f"Постой {s.price_board} ₽/мес (в бюджете)"

            if target_price > 0:
                if target_price <= max_p:
                    bonus += 0.22
                    reasons.append(label)
                else:
                    bonus -= 0.25

        if not reasons and s.discipline:
            reasons.append(f"Направление: {s.discipline}")

        raw_total = max(0.0, base_score * 0.75 + bonus)
        match_percent = min(97, max(45, int(round(45 + raw_total * 45))))

        results.append({
            "stable": s,
            "score": match_percent,
            "reasons": reasons[:3],
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
