"""Personalized re-ranking of recognized dishes against a user profile.

Usage: python3 personalize.py <work_dir>
  - reads <work_dir>/recognize.json
  - reads ~/.claude/skills/menu-vision/profile.json if present (else no-op)
  - writes back <work_dir>/recognize.json with these fields per dish:
      personal_score:    1-5 (post-rerank, replaces recommend for display)
      personal_blocked:  bool, true if hard-blocked (allergen / dietary)
      personal_reasons:  list of short Chinese strings explaining adjustments
      original_recommend: int, the original LLM-given recommend value
"""
import json
import os
import sys

WORK = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MV_WORK_DIR", ".")
PROFILE_PATH = os.path.expanduser("~/.claude/skills/menu-vision/profile.json")

# Loose mapping: any of these keywords appearing in an ingredient name → treated as "内脏"
ORGAN_KEYWORDS = ["肝", "肾", "肠", "胃", "肚", "心", "舌", "脑", "内脏"]


def load_profile():
    if not os.path.exists(PROFILE_PATH):
        return None
    try:
        with open(PROFILE_PATH) as f:
            data = json.load(f)
        data.pop("_note", None)
        return data
    except Exception as e:
        print(f"  ! profile.json malformed: {e}, skipping personalization")
        return None


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def personalize_one(dish, profile):
    """Return (score, warnings, reasons) tuple.
    warnings: red-flag notices like allergens/dietary conflicts (display-only, score unchanged).
    reasons: soft adjustments (flavor match, dislikes, budget).
    """
    warnings = []
    reasons = []
    base = dish.get("recommend") or 3

    # ---- Warnings (do not zero score; just flag) ----
    allergens = set(profile.get("allergens") or [])
    dish_allergens = set(dish.get("allergens") or [])
    hit_allergens = allergens & dish_allergens
    if hit_allergens:
        warnings.append(f"⚠ 含过敏原: {', '.join(hit_allergens)}")

    restrictions = set(profile.get("dietary_restrictions") or [])
    if restrictions:
        dish_tags = set(dish.get("dietary_tags") or [])
        if "vegetarian" in restrictions and "vegetarian" not in dish_tags:
            if dish.get("main_ingredient") in {"meat", "seafood"}:
                warnings.append("⚠ 含肉/海鲜，非素食")
        if "vegan" in restrictions and "vegan" not in dish_tags:
            if dish.get("main_ingredient") in {"meat", "seafood", "egg"} or \
               "dairy" in (dish.get("allergens") or []):
                warnings.append("⚠ 非严格素食")
        if "halal" in restrictions and "halal" not in dish_tags:
            if any(w in (dish.get("name") or "") for w in ["猪", "Pork", "pork"]):
                warnings.append("⚠ 含猪肉，非清真")

    # ---- Soft adjustments ----
    score = float(base)

    # Spicy over limit
    max_spicy = profile.get("max_spicy")
    if max_spicy is not None:
        dish_spicy = dish.get("spicy_level") or 0
        if dish_spicy > max_spicy:
            delta = -2 if dish_spicy - max_spicy >= 2 else -1
            score += delta
            reasons.append(f"辣度超你的上限 (-{abs(delta)})")

    # Flavor preferences match
    prefs = set(profile.get("flavor_preferences") or [])
    flavor = dish.get("flavor") or ""
    matched_flavors = [p for p in prefs if p and p in flavor]
    if matched_flavors:
        score += 1
        reasons.append(f"对你口味 ({', '.join(matched_flavors)}) +1")

    # Disliked ingredients
    dislikes = set(profile.get("disliked_ingredients") or [])
    ingredients = dish.get("ingredients") or []
    hit_dislikes = []
    for d in dislikes:
        if d in ORGAN_KEYWORDS or d == "内脏":
            # organ fuzzy match
            for ing in ingredients:
                if any(k in ing for k in ORGAN_KEYWORDS):
                    hit_dislikes.append(ing)
                    break
        else:
            for ing in ingredients:
                if d in ing:
                    hit_dislikes.append(ing)
                    break
    if hit_dislikes:
        score -= 2
        reasons.append(f"含你不吃的: {', '.join(set(hit_dislikes))} (-2)")

    # Budget (optional)
    budget = profile.get("budget_per_dish")
    price = dish.get("price")
    if budget and price:
        if price > budget * 1.5:
            score -= 1
            reasons.append(f"超出预算 (-1)")
        elif price <= budget * 0.7:
            score += 0.5
            reasons.append(f"低于预算")

    # Classic boost (well-known dishes get a small bump if no negatives)
    classic = dish.get("classic_score") or 0
    if classic >= 9 and not reasons:
        score += 0.5
        reasons.append(f"经典菜")

    score = clamp(int(round(score)), 1, 5)
    return score, warnings, reasons


def main():
    rec_path = os.path.join(WORK, "recognize.json")
    if not os.path.exists(rec_path):
        print(f"  ! {rec_path} not found, nothing to personalize")
        sys.exit(0)

    profile = load_profile()
    if not profile:
        print("  · no profile.json found, skipping personalization (using LLM scores)")
        return

    with open(rec_path) as f:
        data = json.load(f)

    dishes = data.get("dishes") or []
    print(f"  · personalizing {len(dishes)} dishes against profile")
    for dish in dishes:
        score, warnings, reasons = personalize_one(dish, profile)
        dish["original_recommend"] = dish.get("recommend")
        dish["personal_score"] = score
        dish["personal_warnings"] = warnings
        dish["personal_reasons"] = reasons
        # Overwrite recommend so downstream compose / display uses personal score
        dish["recommend"] = score

    # Do NOT reorder — preserve original menu sequence so user reads in original layout
    with open(rec_path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # Summary
    n_warned = sum(1 for d in dishes if d.get("personal_warnings"))
    n_boosted = sum(1 for d in dishes if (d.get("personal_score") or 0) > (d.get("original_recommend") or 0))
    n_lowered = sum(1 for d in dishes if (d.get("personal_score") or 0) < (d.get("original_recommend") or 0))
    print(f"  · ⚠ 提示: {n_warned}, ↑ 加分: {n_boosted}, ↓ 减分: {n_lowered}")


if __name__ == "__main__":
    main()
