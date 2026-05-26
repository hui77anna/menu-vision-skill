"""Personalized warning injection for recognized dishes against a user profile.

v4 change: star/score logic removed. Only warnings are computed and injected.
Downstream compose_menu.py uses personal_warnings for row 4 (red text).

Usage: python3 personalize.py <work_dir>
  - reads <work_dir>/recognize.json
  - reads ~/.claude/skills/menu-vision/profile.json if present (else no-op)
  - writes back <work_dir>/recognize.json with these fields per dish:
      personal_warnings: list of short Chinese warning strings (allergens / dietary / disliked)
      personal_blocked:  bool, true if hard-blocked (allergen / dietary conflict)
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


def personalize_one(dish, profile):
    """Return (warnings, blocked) tuple.
    warnings: red-flag notices (allergens / dietary conflicts / disliked ingredients).
    blocked:  True if a hard constraint (allergen or mandatory dietary) is violated.
    """
    warnings = []
    blocked = False

    # ---- Allergen warnings ----
    allergens = set(profile.get("allergens") or [])
    dish_allergens = set(dish.get("allergens") or [])
    hit_allergens = allergens & dish_allergens
    if hit_allergens:
        label_map = {
            "peanut": "花生", "seafood": "海鲜", "dairy": "乳制品",
            "gluten": "麸质", "tree_nut": "坚果", "egg": "蛋", "soy": "大豆"
        }
        labels = [label_map.get(a, a) for a in hit_allergens]
        warnings.append(f"含过敏原：{'、'.join(labels)}")
        blocked = True

    # ---- Dietary restriction warnings ----
    restrictions = set(profile.get("dietary_restrictions") or [])
    if restrictions:
        dish_tags = set(dish.get("dietary_tags") or [])
        if "vegetarian" in restrictions and "vegetarian" not in dish_tags:
            if dish.get("main_ingredient") in {"meat", "seafood"}:
                warnings.append("含肉/海鲜，非素食")
                blocked = True
        if "vegan" in restrictions and "vegan" not in dish_tags:
            if dish.get("main_ingredient") in {"meat", "seafood", "egg"} or \
               "dairy" in (dish.get("allergens") or []):
                warnings.append("非严格素食")
                blocked = True
        if "halal" in restrictions and "halal" not in dish_tags:
            if any(w in (dish.get("name") or "") for w in ["猪", "Pork", "pork"]):
                warnings.append("含猪肉，非清真")
                blocked = True

    # ---- Disliked ingredients warnings ----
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
        warnings.append(f"含你不吃的：{'、'.join(set(hit_dislikes))}")

    # ---- Spicy over limit (warning only, no score change) ----
    max_spicy = profile.get("max_spicy")
    if max_spicy is not None:
        dish_spicy = dish.get("spicy_level") or 0
        if dish_spicy > max_spicy:
            level_map = {1: "微辣", 2: "中辣", 3: "很辣"}
            warnings.append(f"辣度 {level_map.get(dish_spicy, str(dish_spicy))}，超你的上限")

    return warnings, blocked


def main():
    rec_path = os.path.join(WORK, "recognize.json")
    if not os.path.exists(rec_path):
        print(f"  ! {rec_path} not found, nothing to personalize")
        sys.exit(0)

    profile = load_profile()
    if not profile:
        print("  · no profile.json found, skipping personalization")
        return

    with open(rec_path) as f:
        data = json.load(f)

    dishes = data.get("dishes") or []
    print(f"  · personalizing {len(dishes)} dishes against profile")
    for dish in dishes:
        warnings, blocked = personalize_one(dish, profile)
        dish["personal_warnings"] = warnings
        dish["personal_blocked"] = blocked
        # Remove legacy score fields if present (v4: no star scoring)
        dish.pop("personal_score", None)
        dish.pop("personal_reasons", None)
        dish.pop("original_recommend", None)

    with open(rec_path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    n_warned = sum(1 for d in dishes if d.get("personal_warnings"))
    n_blocked = sum(1 for d in dishes if d.get("personal_blocked"))
    print(f"  · 警告: {n_warned} 道  ·  硬屏蔽: {n_blocked} 道")


if __name__ == "__main__":
    main()
