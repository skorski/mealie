"""Rule-based recipe features, used until (or when) a recipe has no current LLM label.

Parses free-text ingredient lines into a canonical name, an estimated weight in
grams, and a role, and derives a dish name from the recipe name.
"""

import re
from dataclasses import dataclass
from fractions import Fraction

UNICODE_FRACTIONS = {
    "¼": "1/4",
    "½": "1/2",
    "¾": "3/4",
    "⅓": "1/3",
    "⅔": "2/3",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8",
    "⅕": "1/5",
    "⅙": "1/6",
}

# Unit name -> (kind, factor). Volume factors are in cups, weight factors in grams.
UNITS: dict[str, tuple[str, float]] = {}
for names, kind, factor in [
    (("cup", "cups", "c"), "volume", 1.0),
    (("tablespoon", "tablespoons", "tbsp", "tbs", "tbl", "tbsps"), "volume", 1 / 16),
    (("teaspoon", "teaspoons", "tsp", "tsps"), "volume", 1 / 48),
    (("pint", "pints", "pt"), "volume", 2.0),
    (("quart", "quarts", "qt"), "volume", 4.0),
    (("ml", "milliliter", "milliliters", "millilitre", "millilitres"), "volume", 1 / 240),
    (("l", "liter", "liters", "litre", "litres"), "volume", 1000 / 240),
    (("g", "gram", "grams", "gr"), "weight", 1.0),
    (("kg", "kilogram", "kilograms"), "weight", 1000.0),
    (("oz", "ounce", "ounces"), "weight", 28.35),
    (("lb", "lbs", "pound", "pounds"), "weight", 453.6),
    (("stick", "sticks"), "weight", 113.0),
    (("pinch", "pinches", "dash", "dashes"), "weight", 0.4),
]:
    for name in names:
        UNITS[name] = (kind, factor)

# Synonym -> canonical name. Checked as whole words, longest first.
SYNONYMS = {
    "all-purpose flour": "flour",
    "all purpose flour": "flour",
    "unbleached flour": "flour",
    "plain flour": "flour",
    "granulated sugar": "sugar",
    "white sugar": "sugar",
    "caster sugar": "sugar",
    "confectioners sugar": "powdered sugar",
    "confectioner's sugar": "powdered sugar",
    "icing sugar": "powdered sugar",
    "light brown sugar": "brown sugar",
    "dark brown sugar": "brown sugar",
    "unsalted butter": "butter",
    "salted butter": "butter",
    "kosher salt": "salt",
    "sea salt": "salt",
    "table salt": "salt",
    "fine salt": "salt",
    "pure vanilla extract": "vanilla extract",
    "vanilla": "vanilla extract",
    "whole milk": "milk",
    "large eggs": "egg",
    "large egg": "egg",
    "eggs": "egg",
    "egg yolks": "egg yolk",
    "egg whites": "egg white",
    "extra virgin olive oil": "olive oil",
    "extra-virgin olive oil": "olive oil",
    "vegetable oil": "oil",
    "canola oil": "oil",
    "ground beef": "ground beef",
    "garlic cloves": "garlic",
    "cloves garlic": "garlic",
    "garlic clove": "garlic",
    "yellow onion": "onion",
    "white onion": "onion",
    "heavy cream": "heavy cream",
    "heavy whipping cream": "heavy cream",
}

# Canonical name -> grams per cup.
DENSITY = {
    "flour": 120,
    "bread flour": 127,
    "whole wheat flour": 120,
    "almond flour": 96,
    "cornstarch": 128,
    "sugar": 200,
    "brown sugar": 213,
    "powdered sugar": 120,
    "butter": 227,
    "shortening": 192,
    "oil": 218,
    "olive oil": 216,
    "milk": 240,
    "water": 240,
    "heavy cream": 238,
    "sour cream": 242,
    "buttermilk": 242,
    "yogurt": 245,
    "honey": 340,
    "maple syrup": 315,
    "cocoa powder": 85,
    "rolled oats": 90,
    "rice": 185,
    "chocolate chips": 170,
    "salt": 288,
    "baking powder": 192,
    "baking soda": 220,
    "vanilla extract": 208,
    "anise extract": 208,
    "almond extract": 208,
    "anise seed": 100,
    "cinnamon": 125,
    "broth": 240,
    "chicken broth": 240,
    "beef broth": 240,
    "wine": 240,
    "red wine": 240,
    "white wine": 240,
    "tomato paste": 262,
    "crushed tomatoes": 240,
    "parmesan": 100,
}
DEFAULT_LIQUID_DENSITY = 240

# Canonical name -> grams for one counted item.
EACH = {
    "egg": 50,
    "egg yolk": 18,
    "egg white": 30,
    "garlic": 5,
    "onion": 150,
    "shallot": 40,
    "carrot": 60,
    "celery": 40,
    "lemon": 100,
    "lime": 65,
    "banana": 120,
    "apple": 180,
    "potato": 210,
    "tomato": 120,
    "bay leaf": 0.2,
}

ROLES: list[tuple[str, tuple[str, ...]]] = [
    ("egg", ("egg",)),
    ("leavener", ("baking powder", "baking soda", "yeast", "cream of tartar")),
    ("salt", ("salt",)),
    ("flour-starch", ("flour", "cornstarch", "starch", "meal", "oats")),
    ("sugar-sweetener", ("sugar", "honey", "syrup", "molasses", "sweetener")),
    ("fat", ("butter", "oil", "shortening", "lard", "margarine")),
    ("cheese", ("cheese", "parmesan", "mozzarella", "ricotta", "mascarpone", "cheddar", "pecorino")),
    ("dairy", ("milk", "cream", "yogurt", "buttermilk", "half-and-half")),
    ("liquid", ("water", "broth", "stock", "wine", "juice", "vinegar", "beer")),
    (
        "protein",
        ("beef", "pork", "chicken", "turkey", "lamb", "veal", "sausage", "bacon", "pancetta", "fish", "shrimp", "tofu"),
    ),
    ("grain-pasta", ("pasta", "spaghetti", "noodle", "rice", "linguine", "penne", "pappardelle", "tagliatelle")),
    ("nut-seed", ("almond", "walnut", "pecan", "peanut", "hazelnut", "pistachio", "sesame", "seed")),
    ("herb", ("basil", "parsley", "cilantro", "thyme", "oregano", "rosemary", "sage", "dill", "mint", "bay leaf")),
    (
        "flavoring-spice",
        ("extract", "vanilla", "anise", "cinnamon", "nutmeg", "pepper", "paprika", "cumin", "zest", "cocoa", "spice"),
    ),
    ("fruit", ("apple", "banana", "berry", "berries", "lemon", "lime", "orange", "cherry", "peach", "raisin")),
    (
        "vegetable",
        ("onion", "garlic", "carrot", "celery", "tomato", "potato", "pepper", "spinach", "mushroom", "zucchini"),
    ),
    ("sauce-condiment", ("sauce", "ketchup", "mustard", "mayonnaise", "paste")),
]

DESCRIPTORS = {
    "large",
    "small",
    "medium",
    "fresh",
    "freshly",
    "chopped",
    "finely",
    "roughly",
    "coarsely",
    "diced",
    "minced",
    "sliced",
    "thinly",
    "grated",
    "ground",
    "melted",
    "softened",
    "cooled",
    "room",
    "temperature",
    "packed",
    "lightly",
    "divided",
    "sifted",
    "cold",
    "warm",
    "whole",
    "about",
    "plus",
    "more",
    "for",
    "of",
    "and",
    "or",
    "to",
    "taste",
    "optional",
    "pure",
    "good",
    "quality",
    "organic",
    "a",
    "an",
    "the",
    "slightly",
    "peeled",
    "cut",
    "into",
    "pieces",
    "piece",
    "inch",
    "can",
    "cans",
    "jar",
    "package",
    "packages",
    "bunch",
    "clove",
    "cloves",
    "stalk",
    "stalks",
    "rib",
    "ribs",
    "sprig",
    "sprigs",
    "handful",
}
OPTIONAL_HINTS = ("optional", "to taste", "for serving", "for garnish", "for dusting", "for the pan", "for greasing")
DISH_STOPWORDS = {
    "best",
    "easy",
    "easiest",
    "classic",
    "authentic",
    "homemade",
    "perfect",
    "simple",
    "ultimate",
    "quick",
    "recipe",
    "the",
    "my",
    "our",
    "favorite",
    "traditional",
    "family",
    "copycat",
    "healthy",
    "delicious",
    "amazing",
    "famous",
    "a",
    "an",
}

NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
QUANTITY = re.compile(rf"^\s*({NUMBER})(?:\s*(?:-|–|to)\s*({NUMBER}))?")
PACKAGE_WEIGHT = re.compile(
    r"\(\s*(\d+(?:\.\d+)?)\s*-?\s*(oz|ounces?|g|grams?|lbs?|pounds?)\.?\s*\)\s*(?:can|cans|jar|jars|package|packages|box|bag|tin)\b",
    re.IGNORECASE,
)
GRAMS_IN_TEXT = re.compile(r"\(?\s*(\d+(?:\.\d+)?)\s*(g|grams?|kg)\b\s*\)?", re.IGNORECASE)
PARENTHESES = re.compile(r"\([^)]*\)")


@dataclass
class ParsedIngredient:
    index: int
    line: str
    canonical: str | None
    grams: float | None
    optional: bool
    role: str


def _number(text: str) -> float:
    total = Fraction(0)
    for part in text.split():
        total += Fraction(part)
    return float(total)


def _normalize_fractions(text: str) -> str:
    for char, value in UNICODE_FRACTIONS.items():
        text = re.sub(rf"(\d){char}", rf"\1 {value}", text)
        text = text.replace(char, value)
    return text


def _singular(word: str) -> str:
    if word in ("leaves", "loaves"):
        return word[:-3] + "f"
    if word.endswith(("kies", "nies", "thies", "gies", "pies")):
        return word[:-1]
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("oes") and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us")) and len(word) > 3:
        return word[:-1]
    return word


# Exact names that mean the same ingredient. Dried herbs stay apart from fresh ones, and ground meat from cuts,
# because they behave differently in a recipe.
CANONICAL_ALIASES = {
    "all purpose flour": "flour", "all-purpose flour": "flour", "plain flour": "flour", "unbleached flour": "flour",
    "granulated sugar": "sugar", "white sugar": "sugar", "caster sugar": "sugar",
    "confectioners sugar": "powdered sugar", "confectioners' sugar": "powdered sugar", "icing sugar": "powdered sugar",
    "unsalted butter": "butter", "salted butter": "butter",
    "kosher salt": "salt", "sea salt": "salt", "table salt": "salt", "fine salt": "salt", "fine sea salt": "salt",
    "pure vanilla extract": "vanilla extract", "whole milk": "milk", "large egg": "egg",
    "extra virgin olive oil": "olive oil",
    "vegetable oil": "neutral oil", "canola oil": "neutral oil", "oil": "neutral oil", "sunflower oil": "neutral oil",
    "garlic clove": "garlic", "clove garlic": "garlic", "clove of garlic": "garlic",
    "yellow onion": "onion", "white onion": "onion", "brown onion": "onion",
    "heavy whipping cream": "heavy cream", "whipping cream": "heavy cream",
    "freshly ground black pepper": "black pepper", "ground black pepper": "black pepper",
    "parmesan cheese": "parmesan", "parmigiano reggiano": "parmesan", "parmigiano-reggiano": "parmesan",
    "cheddar cheese": "cheddar", "mozzarella cheese": "mozzarella", "ricotta cheese": "ricotta",
    "gruyere cheese": "gruyere", "feta cheese": "feta", "provolone cheese": "provolone", "fontina cheese": "fontina",
    "mascarpone cheese": "mascarpone", "pecorino cheese": "pecorino", "pecorino romano cheese": "pecorino romano",
    "monterey jack cheese": "monterey jack", "cayenne pepper": "cayenne",
    "green onion": "scallion", "spring onion": "scallion",
    "ground cinnamon": "cinnamon", "ground nutmeg": "nutmeg", "ground cumin": "cumin", "ground coriander": "coriander",
    "ground turmeric": "turmeric", "ground allspice": "allspice", "ground cardamom": "cardamom",
    "ground clove": "clove",
    "fresh ginger": "ginger", "fresh ginger root": "ginger", "ginger root": "ginger",
    "chicken broth": "chicken stock", "beef broth": "beef stock", "vegetable broth": "vegetable stock",
    "panko breadcrumb": "panko", "panko bread crumb": "panko", "bread crumb": "breadcrumb",
    "oat": "oats", "rolled oat": "rolled oats", "old-fashioned oat": "rolled oats", "old fashioned oat": "rolled oats",
}  # fmt: skip
# Names whose usual form is plural, or that only look plural.
PLURAL_FORMS = {"oats", "grits", "greens", "sprinkles", "molasses", "bitters", "schnapps", "citrus", "swiss"}


def normalize_canonical(name: str | None) -> str | None:
    """One name for one ingredient: lowercase, singular, and without synonyms."""
    if not name:
        return name
    text = " ".join(name.lower().strip().split())
    text = text.replace("semi-sweet", "semisweet").replace("gruyère", "gruyere").replace("extra-virgin", "extra virgin")
    text = CANONICAL_ALIASES.get(text, text)
    words = text.split(" ")
    if words[-1] not in PLURAL_FORMS:
        words[-1] = _singular(words[-1])
    text = " ".join(words)
    return CANONICAL_ALIASES.get(text, text) or None


def canonical_name(text: str) -> str | None:
    text = PARENTHESES.sub(" ", text.lower())
    text = text.split(",")[0]
    for synonym in sorted(SYNONYMS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(synonym)}\b", text):
            return SYNONYMS[synonym]
    words = [w for w in re.findall(r"[a-z][a-z'-]*", text) if w not in DESCRIPTORS and w not in UNITS]
    if not words:
        return None
    name = " ".join(words[:-1] + [_singular(words[-1])])
    return SYNONYMS.get(name, name)


def role_for(canonical: str | None) -> str:
    if not canonical:
        return "other"
    for role, words in ROLES:
        if any(re.search(rf"\b{re.escape(word)}", canonical) for word in words):
            return role
    return "other"


def parse_line(index: int, line: str) -> ParsedIngredient:
    text = _normalize_fractions(line)
    lower = text.lower()
    optional = any(hint in lower for hint in OPTIONAL_HINTS)
    if text.rstrip().endswith(":") and not QUANTITY.match(text):
        return ParsedIngredient(index, line, None, None, False, "other")

    explicit = GRAMS_IN_TEXT.search(text)
    quantity_match = QUANTITY.match(text)
    rest = text[quantity_match.end() :] if quantity_match else text
    rest_words = rest.strip().split()
    unit = None
    if rest_words:
        token = rest_words[0].lower().rstrip(".")
        if token in UNITS:
            unit = token
            rest = rest.strip()[len(rest_words[0]) :]
    canonical = canonical_name(rest)

    grams: float | None = None
    package = PACKAGE_WEIGHT.search(text)
    if package and quantity_match and package.start() >= quantity_match.end() - 1:
        unit_name = package.group(2).lower().rstrip("s")
        per = (
            float(package.group(1))
            * {"oz": 28.35, "ounce": 28.35, "g": 1.0, "gram": 1.0, "lb": 453.6, "pound": 453.6}[unit_name]
        )
        grams = round(_number(quantity_match.group(1)) * per, 1)
        return ParsedIngredient(
            index,
            line,
            canonical_name(PACKAGE_WEIGHT.sub(" ", rest)),
            grams,
            optional,
            role_for(canonical_name(PACKAGE_WEIGHT.sub(" ", rest))),
        )
    if explicit and (not quantity_match or explicit.start() > quantity_match.end()):
        value = float(explicit.group(1))
        grams = value * 1000 if explicit.group(2).lower() == "kg" else value
    elif quantity_match:
        low = _number(quantity_match.group(1))
        high = _number(quantity_match.group(2)) if quantity_match.group(2) else low
        amount = (low + high) / 2
        if unit:
            kind, factor = UNITS[unit]
            if kind == "weight":
                grams = amount * factor
            elif canonical in DENSITY:
                grams = amount * factor * DENSITY[canonical]
            elif role_for(canonical) in ("liquid", "dairy"):
                grams = amount * factor * DEFAULT_LIQUID_DENSITY
        elif canonical in EACH:
            grams = amount * EACH[canonical]
    if grams is not None:
        grams = round(grams, 1)
    return ParsedIngredient(index, line, canonical, grams, optional, role_for(canonical))


def parse_lines(lines: list[str]) -> list[ParsedIngredient]:
    return [parse_line(index, line) for index, line in enumerate(lines)]


def dish_from_name(name: str) -> str:
    """A dish name from a recipe title: drop filler words and possessives, singularize the last word."""
    text = PARENTHESES.sub(" ", name.lower())
    text = re.split(r"\s[|–—:-]\s", text)[0]
    words = [w for w in re.findall(r"[a-z][a-z'-]*", text) if not w.endswith("'s")]
    words = [w for w in words if w not in DISH_STOPWORDS]
    if not words:
        return name.strip().lower()
    return " ".join(words[:-1] + [_singular(words[-1])])


def dish_key(dish: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", dish.lower()))


# Keyword -> (family, kind), checked against the recipe name, categories and tags in order.
KIND_KEYWORDS: list[tuple[tuple[str, ...], str, str]] = [
    (("cocktail", "martini", "margarita", "sangria", "spritz"), "drink", "cocktail"),
    (("mocktail", "lemonade", "punch"), "drink", "mocktail"),
    (("smoothie", "milkshake", "shake"), "drink", "smoothie-shake"),
    (("latte", "coffee", "tea", "cocoa", "chocolate drink"), "drink", "coffee-tea"),
    (("cookie", "pizzelle", "biscotti", "snickerdoodle", "macaron", "shortbread"), "dessert", "cookie"),
    (("brownie", "blondie", "bars"), "dessert", "bar-brownie"),
    (("cupcake",), "dessert", "cupcake"),
    (("cheesecake", "cake", "torte"), "dessert", "cake"),
    (
        ("pot pie", "shepherd's pie", "shepherds pie", "cottage pie", "tomato pie", "meat pie", "pizza rustica"),
        "main",
        "savory-pie",
    ),
    (("tart", "galette"), "dessert", "tart"),
    (("pie", "cobbler", "crisp", "crumble"), "dessert", "pie"),
    (("ice cream", "gelato", "sorbet", "popsicle", "semifreddo"), "dessert", "frozen"),
    (("pudding", "custard", "panna cotta", "mousse", "flan", "creme brulee"), "dessert", "pudding-custard"),
    (("fudge", "truffle", "candy", "toffee", "brittle", "marshmallow", "caramel"), "dessert", "candy-confection"),
    (("cannoli", "eclair", "croissant", "danish", "puff", "baklava", "strudel"), "dessert", "pastry"),
    (("muffin",), "bread", "muffin"),
    (("scone", "biscuit"), "bread", "biscuit-scone"),
    (("roll", "bun"), "bread", "rolls-buns"),
    (("flatbread", "naan", "pita", "tortilla", "focaccia"), "bread", "flatbread"),
    (("banana bread", "zucchini bread", "quick bread", "cornbread", "loaf"), "bread", "quick-bread"),
    (("bread", "brioche", "challah", "sourdough", "bagel"), "bread", "yeast-bread"),
    (("pancake", "waffle", "crepe", "french toast"), "breakfast", "pancake-waffle"),
    (("oatmeal", "granola", "overnight oats", "porridge"), "breakfast", "oats-cereal"),
    (("omelet", "frittata", "scrambled", "quiche", "shakshuka"), "breakfast", "eggs"),
    (("chili",), "soup", "chili"),
    (("chowder", "bisque"), "soup", "chowder"),
    (("soup", "pho", "ramen", "broth"), "soup", "broth-soup"),
    (("slaw",), "salad", "slaw"),
    (("pasta salad",), "salad", "pasta-salad"),
    (("salad",), "salad", "green-salad"),
    (("dressing", "vinaigrette"), "sauce-condiment", "dressing"),
    (("sauce", "gravy", "pesto", "salsa", "ragu", "bolognese", "marinara"), "sauce-condiment", "sauce"),
    (("pickle", "kimchi", "sauerkraut"), "sauce-condiment", "pickle-ferment"),
    (("dip", "hummus", "guacamole", "queso"), "appetizer-snack", "dip"),
    (("casserole", "bake", "lasagna", "gratin", "enchilada"), "main", "casserole"),
    (("stir-fry", "stir fry", "lo mein", "fried rice"), "main", "stir-fry"),
    (("curry", "tikka", "masala", "korma"), "main", "curry"),
    (("stew", "braise", "braised", "pot roast", "goulash"), "main", "stew-braise"),
    (("pizza", "calzone", "stromboli"), "main", "pizza"),
    (("taco", "burrito", "wrap", "quesadilla", "fajita"), "main", "tacos-wraps"),
    (("burger", "sandwich", "sliders", "panini"), "main", "sandwich-burger"),
    (("noodle", "udon", "soba", "pad thai"), "main", "noodles"),
    (
        (
            "spaghetti",
            "pasta",
            "penne",
            "linguine",
            "fettuccine",
            "rigatoni",
            "pappardelle",
            "gnocchi",
            "mac and cheese",
        ),
        "main",
        "pasta",
    ),
    (("risotto", "paella", "pilaf", "biryani", "jambalaya"), "main", "rice-dish"),
    (("bowl",), "main", "bowl"),
    (("sheet pan",), "main", "sheet-pan"),
    (("slow cooker", "crockpot", "crock pot", "instant pot"), "main", "slow-cooker"),
    (("grilled", "kebab", "skewer", "bbq"), "main", "grilled"),
    (("roast", "roasted"), "main", "roast"),
    (("potato", "fries", "mashed"), "side", "potato"),
]
CATEGORY_FAMILIES = {
    "dessert": "dessert",
    "desserts": "dessert",
    "breakfast": "breakfast",
    "brunch": "breakfast",
    "bread": "bread",
    "breads": "bread",
    "soup": "soup",
    "soups": "soup",
    "salad": "salad",
    "salads": "salad",
    "side dish": "side",
    "side": "side",
    "sides": "side",
    "appetizer": "appetizer-snack",
    "appetizers": "appetizer-snack",
    "snack": "appetizer-snack",
    "snacks": "appetizer-snack",
    "drink": "drink",
    "drinks": "drink",
    "beverage": "drink",
    "cocktail": "drink",
    "main course": "main",
    "main": "main",
    "dinner": "main",
    "entree": "main",
}
CUISINE_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (
        (
            "italian",
            "pasta",
            "risotto",
            "pizzelle",
            "cannoli",
            "bolognese",
            "lasagna",
            "tiramisu",
            "focaccia",
            "gnocchi",
        ),
        "italian",
    ),
    (("mexican", "taco", "enchilada", "burrito", "quesadilla", "salsa", "tamale", "mole"), "mexican"),
    (("korean", "kimchi", "bibimbap", "bulgogi", "gochujang", "japchae", "tteokbokki"), "korean"),
    (("japanese", "miso", "teriyaki", "ramen", "udon", "soba", "katsu", "tempura", "onigiri"), "japanese"),
    (("chinese", "szechuan", "sichuan", "lo mein", "dumpling", "wonton", "char siu", "kung pao"), "chinese"),
    (("thai", "pad thai", "tom yum", "green curry", "red curry"), "thai"),
    (("vietnamese", "pho", "banh mi"), "vietnamese"),
    (("indian", "tikka", "masala", "dal", "biryani", "naan", "paneer", "korma", "chana"), "indian"),
    (("greek", "tzatziki", "spanakopita", "souvlaki", "feta"), "greek"),
    (("french", "coq au vin", "ratatouille", "crepe", "quiche", "brioche"), "french"),
    (("spanish", "paella", "tapas", "chorizo"), "spanish"),
    (("middle eastern", "hummus", "falafel", "shawarma", "tahini", "za'atar"), "middle-eastern"),
]
MAIN_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("beef", "steak", "brisket", "chuck"), "beef"),
    (("pork", "bacon", "ham", "sausage", "pancetta", "prosciutto"), "pork"),
    (("chicken",), "chicken"),
    (("turkey",), "turkey"),
    (("lamb",), "lamb"),
    (("salmon", "cod", "tuna", "fish", "tilapia", "halibut"), "fish"),
    (("shrimp", "scallop", "crab", "lobster", "clam", "mussel"), "shellfish"),
    (("tofu", "tempeh"), "tofu-tempeh"),
    (("bean", "lentil", "chickpea"), "beans-legumes"),
    (("mushroom",), "mushrooms"),
    (("potato",), "potatoes"),
    (("chocolate", "cocoa"), "chocolate"),
    (("cheese", "ricotta", "mascarpone"), "cheese-dairy"),
    (("pasta", "noodle", "spaghetti"), "pasta-noodles"),
    (("rice", "quinoa", "oat"), "rice-grains"),
    (("egg",), "egg"),
    (("apple", "berry", "berries", "lemon", "banana", "peach", "cherry", "fruit", "orange"), "fruit"),
    (("almond", "walnut", "pecan", "peanut", "hazelnut", "pistachio"), "nuts"),
]
MEATS = {"beef", "pork", "chicken", "turkey", "lamb", "fish", "shellfish"}


def _contains(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(word)}", text) for word in words)


def classify(
    name: str, categories: list[str], tags: list[str], ingredients: list[ParsedIngredient]
) -> dict[str, str | bool]:
    """Best-effort family, kind, cuisine and main ingredient from keywords."""
    title = name.lower()
    extra = " ".join(categories + tags).lower()
    family, kind = "", ""
    for text in (title, extra):
        for words, fam, knd in KIND_KEYWORDS:
            if _contains(text, words):
                family, kind = fam, knd
                break
        if family:
            break
    if not family:
        family = next((CATEGORY_FAMILIES[c.lower()] for c in categories if c.lower() in CATEGORY_FAMILIES), "main")
        kind = "other"

    cuisine = next((c for words, c in CUISINE_KEYWORDS if _contains(f"{title} {extra}", words)), "other")

    names = " ".join(i.canonical or "" for i in ingredients)
    main = next((m for words, m in MAIN_KEYWORDS if _contains(title, words)), "")
    if not main:
        heaviest = sorted(
            (i for i in ingredients if i.canonical and i.grams and i.role in ("protein", "vegetable", "grain-pasta")),
            key=lambda i: -(i.grams or 0),
        )
        if heaviest:
            main = next((m for words, m in MAIN_KEYWORDS if _contains(heaviest[0].canonical or "", words)), "")
    if not main:
        main = "flour-dough" if family in ("dessert", "bread") and "flour" in names else "other"
    vegetarian = not any(_contains(names, words) for words, m in MAIN_KEYWORDS if m in MEATS)
    return {"family": family, "kind": kind, "cuisine": cuisine, "main_ingredient": main, "vegetarian": vegetarian}
