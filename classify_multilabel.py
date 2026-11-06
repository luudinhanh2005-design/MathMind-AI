import argparse
import re
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE_DIR / "data" / "processed" / "algebra_train.csv"
DEFAULT_OUTPUT = BASE_DIR / "data" / "processed" / "algebra_train_multilabel_v2.csv"
OLD_OUTPUT = BASE_DIR / "data" / "processed" / "algebra_train_multilabel.csv"


LABELS = (
    "linear_system",
    "inequality",
    "quadratic",
    "function",
    "polynomial",
    "exponent_radical",
    "geometry",
    "sequence",
    "integer_problem",
    "number_theory",
    "probability",
    "word_problem",
    "equation",
    "expression",
    "other",
)


def _has(text, pattern):
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _matches(text, patterns):
    return [pattern for pattern in patterns if _has(text, pattern)]


def classify_with_evidence(problem):
    """Phân loại một đề bài theo multi-label.

    Trả về:
        labels: danh sách nhãn theo thứ tự cố định.
        evidence: dict nhãn -> các pattern/ngữ cảnh đã khớp.
    """
    raw_text = str(problem)
    # Bỏ phần code vẽ hình Asymptote khi dò từ khóa; không đụng nội dung gốc.
    raw_text = re.sub(
        r"\[asy\].*?\[/asy\]",
        " ",
        raw_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    raw_text = re.sub(
        r"\\begin\{asy\}.*?\\end\{asy\}",
        " ",
        raw_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    text = raw_text.lower()
    text = re.sub(r"\s+", " ", text).strip()

    evidence = {}

    def add(label, reasons):
        reasons = [reason for reason in reasons if reason]
        if reasons:
            evidence.setdefault(label, [])
            for reason in reasons:
                if reason not in evidence[label]:
                    evidence[label].append(reason)

    has_equals = "=" in text
    has_ineq_symbol = _has(
        text,
        r"(?<!\\)[<>]|\\le\b|\\leq\b|\\ge\b|\\geq\b",
    )
    has_x2 = _has(text, r"[a-z]\s*\^\s*\{?\s*2\s*\}?")

    # Một biến đứng một mình sau "value of", không phải một biểu thức.
    value_of_single_variable = (
        r"\bvalue of \$?(?:x|y|a|b|c|n|k|p|t|m|r|s)\$?"
        r"(?=\s*(?:[\?\.]|,|$|"
        r"\s+(?:if|that|such|when|satisf|is|are|in|for|given)\b))"
    )

    # ------------------------------------------------------------------
    # 1. Hệ phương trình
    # ------------------------------------------------------------------
    linear_system_patterns = [
        r"\bsystem of (?:linear )?equations?\b",
        r"\bsimultaneous equations?\b",
        r"\bsolve the system\b",
        r"\b(?:satisf(?:y|ies|ying)) both (?:of )?(?:the )?equations?\b",
        r"\bboth (?:of )?(?:the )?equations?\b",
        r"\bordered pair\b.{0,120}\bsatisf(?:y|ies|ying)\b.{0,100}\bequations?\b",
        r"\bsum of two numbers\b.{0,120}\bdifference\b",
        r"\bif\b.{0,80}=.{0,80}\band\b.{0,80}\b(?:is|are)\b"
        r".{0,30}\b(?:less|more|greater)\b",
        r"\bgiven that\b.{0,80}=.{0,80}\band\b.{0,80}=",
        r"\bordered pair\b.{0,80}\bsolves? the system\b",
        r"\bordered pair\b.{0,80}\bif\b.{0,80}\\begin\{align",
    ]
    linear_system_core = _matches(
        text,
        [
            r"\bsystem of (?:linear )?equations?\b",
            r"\bsimultaneous equations?\b",
            r"\bsolve the system\b",
            r"\b(?:satisf(?:y|ies|ying)) both (?:of )?(?:the )?equations?\b",
            r"\bboth (?:of )?(?:the )?equations?\b",
            r"\bordered pair\b.{0,120}\bsatisf(?:y|ies|ying)\b.{0,100}\bequations?\b",
        ],
    )
    add("linear_system", linear_system_core)
    if not _has(text, r"\bgeometry\b|\bcoordinates?\b|\bcircle\b|\bfunction\b"):
        add(
            "linear_system",
            _matches(
                text,
                [
                    r"\bsum of two numbers\b.{0,120}\bdifference\b",
                    r"\bif\b.{0,80}=.{0,80}\band\b.{0,80}\b(?:is|are)\b"
                    r".{0,30}\b(?:less|more|greater)\b",
                    r"\bgiven that\b.{0,80}=.{0,80}\band\b.{0,80}=",
                    r"\bordered pair\b.{0,80}\bsolves? the system\b",
                    r"\bordered pair\b.{0,80}\bif\b.{0,80}\\begin\{align",
                ],
            ),
        )

    # ------------------------------------------------------------------
    # 2. Bất phương trình
    # ------------------------------------------------------------------
    inequality_explicit = _has(text, r"\binequalit(?:y|ies)\b")
    inequality_context = _has(
        text,
        r"\bsolve\b|\bfind all\b|\bfor (?:all|which)\b|\bhow many\b"
        r"|\bwhat (?:are|is)\b|\bvalues? of\b|\binterval notation\b"
        r"|\bsatisf(?:y|ies)\b|\btrue that\b"
        r"|\b(?:greatest|least|smallest|largest)\b|\bdetermine\b",
    )
    piecewise_condition = _has(
        text,
        r"\\begin\{cases\}|\bpiecewise\b|\btext\{if\}\b",
    )

    if inequality_explicit:
        add("inequality", ["explicit inequality wording"])
    elif (
        has_ineq_symbol
        and inequality_context
        and not piecewise_condition
        and not _has(text, r"\b[a-z]\s*[<>]=?\s*[a-z]\b")
        and not _has(text, r"\b[a-z]\s*\\ge\b\s*[a-z]\b")
        and not _has(text, r"\b[a-z]\s*\\geq\b\s*[a-z]\b")
        and not _has(text, r"\b[a-z]\s*\\le\b\s*[a-z]\b")
        and not _has(text, r"\b[a-z]\s*\\leq\b\s*[a-z]\b")
    ):
        add("inequality", ["inequality symbol in a solve/values context"])

    if _has(
        text,
        r"\bis (?:not positive|nonpositive|negative|nonnegative)\b",
    ) and _has(text, r"\bvalue of\b|\bfor which\b|\bwhat\b"):
        add("inequality", ["positivity/negativity condition"])

    if _has(text, r"\binterval of all\b"):
        add("inequality", ["interval condition"])

    # ------------------------------------------------------------------
    # 3. Phương trình bậc hai
    # ------------------------------------------------------------------
    circle_context = _has(
        text,
        r"\bcircle\b|\bradius\b|\bdiameter\b|\bcenter of the circle\b",
    )
    quadratic_strong = _matches(
        text,
        [
            r"\bquadratic\b",
            r"\bsecond[- ]degree\b",
            r"\bdiscriminant\b",
            r"\bparabola\b",
            r"\bvertex of\b.{0,40}\b(?:parabola|quadratic|graph)\b",
        ],
    )
    add("quadratic", quadratic_strong)

    if not circle_context:
        add(
            "quadratic",
            _matches(text, [r"\bcompleting the square\b"]),
        )

    quadratic_context = _has(
        text,
        r"\bequations?\b|\broots?\b|\bsolutions?\b|\bzeroes?\b"
        r"|\bminimum\b|\bmaximum\b|\bvertex\b",
    )
    if has_x2 and quadratic_context and not circle_context:
        add("quadratic", ["x^2 with equation/optimization context"])

    if (
        has_x2
        and not circle_context
        and not _has(text, r"\bpiecewise\b|\bcontinuous\b")
        and _has(text, r"\bgraph of\b.{0,30}\by\s*=")
    ):
        add("quadratic", ["graph of a quadratic relation"])

    # ------------------------------------------------------------------
    # 4. Hàm số
    # ------------------------------------------------------------------
    function_context = _has(
        text,
        r"\bfunctions?\b|\bdomain\b|\brange\b|\bpiecewise\b"
        r"|\basymptote\b|\binverse\b|\bcomposition\b"
        r"|\bdefined by\b|\bevaluated\b|\bgraph of\b"
        r"|\b[fghpqrstu]\s*\(\s*x\s*\)\s*=",
    )
    function_patterns = [
        r"\bfunctions?\b",
        r"\bdomain\b",
        r"\brange of (?:the )?function\b",
        r"\bdomain and range\b",
        r"\binverse function\b",
        r"\bcomposition\b",
        r"\bpiecewise\b",
        r"\bcontinuous\b",
        r"\b(?:vertical|horizontal) asymptote\b",
        r"\bnot attainable\b",
    ]
    add("function", _matches(text, function_patterns))
    if function_context:
        add(
            "function",
            _matches(
                text,
                [
                    r"\bf\s*\(\s*x\s*\)",
                    r"\bg\s*\(\s*x\s*\)",
                    r"\bh\s*\(\s*x\s*\)",
                    r"\b[fghpqrstu]\s*\(",
                    r"\b[fghpqrstu]\s*\(\s*x\s*\)",
                    r"\b(?:delta|phi|theta|alpha|beta|gamma|sin|cos|tan|log)\s*\(",
                ],
            ),
        )


    # ------------------------------------------------------------------
    # 5. Đa thức
    # ------------------------------------------------------------------
    polynomial_patterns = [
        r"\bpolynomials?\b",
        r"\b(?:monomial|binomial|trinomial)s?\b",
        r"\bdegree of (?:the )?(?:polynomial|expression)\b",
        r"\bcoefficients?\b",
        r"\bleading coefficient\b",
        r"\bconstant term\b",
    ]
    add("polynomial", _matches(text, polynomial_patterns))

    algebraic_context = _has(
        text,
        r"\$|\\\(|\\\[|[a-z]\s*\^|[a-z]\s*[+\-]",
    )
    factor_patterns = [
        r"\bfactor(?:ed|ize|ise|ization|isation)?\b",
    ]
    if (
        algebraic_context
        and _has(text, factor_patterns[0])
        and not _has(
            text,
            r"\bprime factor|greatest common factor|common factor|factor of \d",
        )
    ):
        add("polynomial", ["factor an algebraic expression"])

    if _has(text, r"\bexpand\b") and algebraic_context:
        add("polynomial", ["expand an algebraic expression"])

    if (
        _has(text, r"\bproduct of\b")
        and algebraic_context
        and _has(text, r"[a-z]\s*\^")
        and not _has(text, r"\broots?\b")
    ):
        add("polynomial", ["product of polynomial expressions"])

    # ------------------------------------------------------------------
    # 6. Lũy thừa và căn thức
    # ------------------------------------------------------------------
    exponent_patterns = [
        r"\\sqrt",
        r"\bsquare root\b",
        r"\bcube root\b",
        r"\bradical\b",
        r"\bexponents?\b",
        r"\bpower of\b",
        r"\brationalize\b",
        r"\bexponential\b",
    ]
    add("exponent_radical", _matches(text, exponent_patterns))

    # ------------------------------------------------------------------
    # 7. Hình học
    # ------------------------------------------------------------------
    geometry_patterns = [
        r"\bcircle\b",
        r"\btriangle\b",
        r"\brectangle\b",
        r"\bradius\b",
        r"\bdiameter\b",
        r"\bperimeter\b",
        r"\barea\b",
        r"\bparabola\b",
        r"\bpolygon\b",
        r"\b\d+-gon\b",
        r"\bangle\b",
        r"\bmidpoint\b",
        r"\bsegment\b",
        r"\bendpoints?\b",
        r"\bdistance between\b",
        r"\bdistance\b.{0,40}\bbetween\b",
        r"\borigin\b",
        r"\bvertices\b",
        r"\bvertex\b",
        r"\bperpendicular\b",
        r"\bparallel\b",
        r"\bslope\b",
        r"\bline\b",
        r"(?<!\w)\$?[xy]\$?-axis\b",
        r"\bcylinder\b",
        r"\bcone\b",
        r"\bsphere\b",
        r"\bgeometry\b",
        r"\bfrom\s*\([^)]*\)\s*to\s*\([^)]*\)",
    ]
    add("geometry", _matches(text, geometry_patterns))

    square_is_geometric = _has(text, r"\bsquare\b") and not _has(
        text,
        r"\bsquare of\b|\bits square\b|\bperfect square\b"
        r"|\bcomplet(?:e|es|ing) the square\b"
        r"|\bsquare feet\b|\bsquare units\b|\bsquare root\b",
    )
    if square_is_geometric:
        add("geometry", ["square as a geometric figure"])

    # ------------------------------------------------------------------
    # 8. Dãy số
    # ------------------------------------------------------------------
    sequence_patterns = [
        r"\bsequences?\b",
        r"\bseries\b",
        r"\barithmetic sequence\b",
        r"\bgeometric sequence\b",
        r"\bcommon difference\b",
        r"\bcommon ratio\b",
        r"\bnth term\b",
        r"\b\d+(?:st|nd|rd|th) term\b",
        r"\bconsecutive terms\b",
        r"\brecursive\b",
        r"\btriangular numbers?\b",
        r"\brow\s+\d+\b",
        r"\bpreceding one\b",
        r"\bfind the sum\b(?=.{0,120}(?:\+|\bdots\b|\.\.\.))",
    ]
    add("sequence", _matches(text, sequence_patterns))

    # ------------------------------------------------------------------
    # 9. Bài toán số nguyên
    # ------------------------------------------------------------------
    integer_patterns = [
        r"\binteger solutions?\b",
        r"\bintegral (?:values?|solutions?)\b",
        r"\bhow many (?:positive |negative |nonnegative )?integers\b",
        r"\bnumber of (?:positive |negative |nonnegative )?integers\b",
        r"\binteger values? of\b",
        r"\bconsecutive (?:positive |negative )?integers?\b",
        r"\bconsecutive (?:even|odd)\b",
        r"\bconsecutive (?:page )?numbers?\b",
        r"\bsquare of an integer\b",
        r"\bsum of (?:all )?(?:the )?(?:positive |negative )?integers\b",
        r"\bproduct of (?:the )?(?:two )?(?:positive )?integers\b",
        r"\bsum of the squares of\b",
        r"\b(?:two|three) positive integers\b",
        r"\bordered pairs?\b.{0,50}\bpositive integers\b",
        r"\b\d+-digit positive integers?\b",
        r"\b(?:two|three|four|five)-digit (?:positive )?(?:integers?|numbers?)\b",
        r"\bpositive integers? from\b",
        r"\bpositive (?:integer )?multiples\b",
        r"\bdifference (?:between|of) the squares\b",
        r"\bdigits add up to\b",
        r"\bproduct\b.{0,40}\btwo integers\b",
        r"\bgiven positive integers\b",
        r"\beven,? positive integers\b",
        r"\bintegers less than\b",
        r"\bpositive integer\b",
        r"\bnegative integer\b",
        r"\bnonnegative integer\b",
        r"\bgreatest integer\b",
        r"\bhow many times\b",
        r"\bodd integers?\b|\beven integers?\b",
        r"\bwhole numbers?\b",
        r"\bparity\b",
        r"\b(?:positive|negative|nonnegative) integers? [a-z]\b",
    ]
    add("integer_problem", _matches(text, integer_patterns))

    # ------------------------------------------------------------------
    # 10. Số học / Number theory
    # ------------------------------------------------------------------
    # Bỏ các cụm chỉ dùng để mô tả dạng đáp án, tránh gán nhãn sai.
    nt_text = re.sub(
        r"(?:not\s+)?divisible by the (?:square|cube) of (?:a|any) prime(?: number)?",
        " ",
        text,
    )
    nt_text = re.sub(
        r"(?:square|cube) of (?:a|any) prime(?: number)?",
        " ",
        nt_text,
    )
    nt_text = re.sub(r"greatest common divisor of 1", " ", nt_text)

    number_theory_patterns = [
        r"\bprimes?\b",
        r"\bprime factors?\b",
        r"\bprime factorization\b",
        r"\bdivisib(?:le|ility)\b",
        r"\bdivisors?\b",
        r"\bgcd\b|\blcm\b",
        r"\bgreatest common (?:divisor|factor)\b",
        r"\bleast common multiple\b",
        r"\bremainder\b",
        r"\bmodulo\b|\bmod\b",
        r"\brelatively prime\b|\bcoprime\b",
        r"\bcomposite\b",
        r"\bperfect squares?\b",
        r"\bcounting numbers?\b",
        r"\b(?:units?|ones?|tens?|hundreds?) digit\b",
        r"\bhow many zeros\b",
    ]
    add("number_theory", _matches(nt_text, number_theory_patterns))

    # ------------------------------------------------------------------
    # 11. Xác suất / Tổ hợp
    # ------------------------------------------------------------------
    probability_patterns = [
        r"\bprobability\b",
        r"\bpermutations?\b",
        r"\bcombinations?\b",
        r"\brandom\b",
        r"\bchance\b",
        r"\bexpected value\b",
        r"\boutcomes?\b",
    ]
    add("probability", _matches(text, probability_patterns))

    # ------------------------------------------------------------------
    # 12. Bài toán có bối cảnh thực tế
    # ------------------------------------------------------------------
    word_scenario_patterns = [
        r"\\\$|\bdollars?\b|\bcents?\b|\bmoney\b|\bcost|\bprice|\bpay|\bearn"
        r"|\bprofit|\binterest\b|\binvest|\bloan|\bdiscount|\bsell|\bbuy|\bpurchase",
        r"\bage\b|\bolder\b|\byounger\b",
        r"\bspeed\b|\bmiles? per hour\b|\bkm/h\b|\bhours?\b"
        r"|\bminutes?\b|\bdays?\b|\bweeks?\b|\byears?\b|\bper hour\b",
        r"\bworkers?\b|\bpainters?\b|\bworking\b|\bjob\b|\bwork-days?\b"
        r"|\bfaucets?\b",
        r"\bmixture\b|\bconcentration\b|\btickets?\b|\bcoins?\b|\bseats?\b",
        r"\bpercent\b|%|\bapples?\b|\bjellybeans?\b|\bpie crusts?\b"
        r"|\bflour\b|\bcups?\b|\bgallons?\b|\bliters?\b",
        r"\bmiles\b|\bpages?\b|\blogs?\b|\bpizza\b|\bscore\b"
        r"|\bbasketball\b|\bshots?\b",
        r"\bgarden\b|\bfence\b|\bfield\b|\bcar\b|\btravel\b"
        r"|\bhike\b|\bwalk\b|\bdrive\b|\bmembers?\b|\bfeet\b"
        r"|\bmeters?\b|\binches?\b|\bpounds?\b|\bforce\b|\bwrench\b"
        r"|\bground\b|\bbounce\b|\balgae\b|\bpond\b|\bpeople\b"
        r"|\bchairs?\b|\broom\b|\bpaperclips?\b|\bweek\b|\bmonth\b"
        r"|\bincome\b|\btax\b|\btake home\b|\bgum\b|\bpieces?\b"
        r"|\bpacks?\b|\bcontainers?\b|\bblueberries?\b|\bzucchinis?\b"
        r"|\bbushes?\b|\bacrobats?\b|\belephants?\b|\blegs?\b"
        r"|\bheads?\b|\bgas\b|\bpressure\b|\bvolume\b|\bliters?\b"
        r"|\binversely proportional\b|\bvary inversely\b|\btest\b"
        r"|\bquestions?\b|\bstudents?\b|\bschool\b|\bpicnic\b|\bexam\b"
        r"|\bclass\b|\bmap\b|\bkilometers?\b|\bcentimeters?\b"
        r"|\bballs?\b|\bbalance\b|\bbows?\b|\bbag\b|\bmarbles?\b"
        r"|\bfriends?\b|\baluminum\b|\bstairs?\b|\bflights?\b|\bbike\b"
        r"|\bbahs?\b|\brahs?\b|\byahs?\b|\bbookstore\b|\bbook\b"
        r"|\bprice\b|\bpennies\b|\bpenny\b|\bmeasles\b"
        r"|\breported\b|\bpercent\b",
    ]
    word_question_patterns = [
        r"\bhow many\b",
        r"\bhow much\b",
        r"\bhow long\b",
        r"\bhow far\b",
        r"\bhow fast\b",
        r"\bhow old\b",
        r"\bhow high\b",
        r"\bwhat day\b",
        r"\bon what day\b",
        r"\bwhat number\b",
        r"\bwhat income\b",
        r"\bwhat should\b",
        r"\bwhat is the smaller\b",
        r"\bin what year\b",
        r"\bat what\b",
        r"\bhow many times\b",
        r"\bwhat price\b",
        r"\bwhat single percent\b",
        r"\bwhich percent\b",
        r"\bhow many cases\b",
        r"\bhow many pennies\b",
        r"\bwhat (?:is|was|are|were|will|would)\b",
        r"\bfind\b",
        r"\bdetermine\b",
        r"\bcalculate\b",
        r"\bwhat fraction\b",
        r"\bwhat fractional part\b",
        r"\bwhat percent\b",
        r"\bat what rate\b",
    ]
    word_scenario_matches = _matches(text, word_scenario_patterns)
    word_question_matches = _matches(text, word_question_patterns)
    if word_scenario_matches and word_question_matches:
        add(
            "word_problem",
            ["scenario: " + word_scenario_matches[0]]
            + ["question: " + word_question_matches[0]],
        )

    # ------------------------------------------------------------------
    # 13. Phương trình
    # ------------------------------------------------------------------
    formula_context = _has(
        text,
        r"\bequation of (?:the |this |a )?(?:circle|line|parabola|graph)\b"
        r"|\b(?:circle|line|parabola)\b.{0,40}\bequation\b"
        r"|\bgraph of (?:the )?equation\b|\bequation whose graph\b",
    )
    solve_context = _has(
        text,
        r"\bsolve\b|\broots?\b|\bsolutions?\b|\bsatisf(?:y|ies|ying)\b"
        r"|\bzeroes?\b",
    )

    if _has(text, r"\bequations?\b") and (
        not formula_context or solve_context
    ):
        add("equation", ["explicit equation wording"])

    if _has(text, r"\bsolve for\b"):
        add("equation", ["solve for"])

    if (
        _has(text, r"\bsolve\b")
        and (has_equals or _has(text, r"\bequations?\b"))
        and not _has(text, r"\binequalit")
    ):
        add("equation", ["solve + equality/equation"])

    add(
        "equation",
        _matches(
            text,
            [
                r"\broots? of\b",
                r"\bsolutions? (?:of|to)\b",
                r"\bzeroes? of\b",
                r"\bsatisf(?:y|ies|ying)\b.{0,60}\bequations?\b",
            ],
        ),
    )

    if (
        _has(text, r"\bsatisf(?:y|ies|ying)\b")
        and (has_equals or _has(text, r"\\frac|\\sqrt|\\\["))
        and not (has_ineq_symbol and not has_equals)
    ):
        add("equation", ["satisfies an equality"])

    if has_equals and _has(
        text, r"\bfind\b.{0,100}\bvalues? of \$?[a-z]\$?(?!\w)"
    ):
        add("equation", ["find values of a variable + equality"])

    if has_equals and _has(
        text,
        r"\bfor (?:all|which) (?:real )?values? of [a-z]\b"
        r".{0,80}\b(?:satisf|such that)\b",
    ):
        add("equation", ["for values such that + equality"])

    if has_equals and _has(text, r"\bdetermine\b.{0,80}\bsuch that\b"):
        add("equation", ["determine such that + equality"])

    if has_equals and _has(
        text, r"\bfind\b.{0,40}\b[a-z]\b.{0,40}\bsuch that\b"
    ):
        add("equation", ["find a variable such that + equality"])

    if has_equals and _has(text, r"\bwhat number\b.{0,80}\bso that\b"):
        add("equation", ["what number makes the equality true"])

    if (
        has_equals
        and _has(text, r"\bfind\b.{0,25}\$?[a-z]\$?\s+if\b")
        and not _has(
            text,
            r"\bgraph\b|\bfunction\b|\bcontinuous\b|\bpiecewise\b",
        )
    ):
        add("equation", ["find a variable if + equality"])


    if has_equals and _has(
        text, r"\blet\b.{0,80}\breal numbers?\b.{0,120}="
    ):
        add("equation", ["real-number relation + equality"])

    if has_equals and _has(
        text, r"\bthere are constants\b.{0,100}="
    ):
        add("equation", ["constants satisfying an equality"])

    if _has(text, r"\bis equal to\b") and _has(
        text, r"\bwhat is the value of \$?[a-z]\$?\b"
    ):
        add("equation", ["is equal to + value of a variable"])

    if has_equals and _has(
        text, r"\bwhat is \$?[a-z]\$?\s*\?"
    ):
        add("equation", ["what is a variable + equality"])

    if has_equals and _has(
        text, r"\bwhat (?:is|are) .{0,40}\b(?:solutions?|roots?)\b"
    ):
        add("equation", ["what are the solutions/roots + equality"])

    if has_equals and _has(
        text, r"\bhow many (?:distinct )?(?:real )?solutions?\b"
    ):
        add("equation", ["how many solutions + equality"])


    if _has(text, r"\\log") and has_equals:
        add("equation", ["logarithmic equality"])

    if _has(text, r"\bis equal to\b") and _has(
        text, r"\bwhat is \$?[a-z]\$?\s*\?"
    ):
        add("equation", ["is equal to + what is a variable"])

    if has_equals and _has(
        text,
        r"\bwhat is the (?:largest|smallest|greatest|least) "
        r"value of \$?[a-z]\$?",
    ):
        add("equation", ["extreme value of a variable + equality"])

    if has_equals and _has(text, r"\bfor what value of\b"):
        add("equation", ["for what value + equality"])







    if _has(text, r"\bfor what value of\b"):
        add("equation", ["for what value"])



    if _has(text, r"\bfind the only positive real number\b"):
        add("equation", ["find the only positive real number"])

    if _has(text, r"\bsum of all possible values\b"):
        add("equation", ["sum of all possible values"])




    if has_equals and _has(
        text,
        r"\bsum of (?:three|two) numbers\b.{0,120}\b(?:is|equal)\b",
    ):
        add("equation", ["sum/difference relations between numbers"])

    if has_equals and _has(text, r"\bthere are values\b"):
        add("equation", ["values satisfying an equality"])

    if has_equals and _has(
        text, r"\bthe result is\b.{0,80}\bwhat is the integer\b"
    ):
        add("equation", ["integer result of an operation"])

    if has_equals and _has(text, r"\bfor all real values\b"):
        add("equation", ["relation for all real values"])

    if has_equals and _has(
        text,
        r"\bwhat is the (?:original number|number|integer)\b",
    ):
        add("equation", ["find the original number/integer"])

    if _has(text, r"\bwhat is the product of all real\b"):
        add("equation", ["product of real solutions"])

    if has_equals and _has(
        text, r"\bwhat is the sum of the values?\b"
    ):
        add("equation", ["sum of values + equality"])

    if has_equals and _has(
        text, r"\bfind\b.{0,20}\$?[a-z]\$?\s*[\.\?]"
    ):
        add("equation", ["find a single variable + equality"])

    if _has(text, r"\bsum of two fractions\b") and _has(
        text, r"\bproduct\b"
    ) and _has(text, r"\bwhat is\b"):
        add("equation", ["sum/product of fractions"])

    # ------------------------------------------------------------------
    # 14. Biểu thức
    # ------------------------------------------------------------------
    expression_patterns = [
        r"\bevaluate\b",
        r"\bsimplify\b",
        r"\bexpression\b",
        r"\bcompute\b",
        r"\bcalculate\b",
        r"\bexpand\b",
        r"\bsimplified value\b",
        r"\bexpress the value of\b",
        r"\bexpress\b.{0,80}\bin the form\b",
        r"\bwe can write\b.{0,100}\bin the form\b",
        r"\bfind the fraction\b",
        r"\bcomplex numbers?\b",
        r"\d+\s*[+\-]\s*\d*\s*i\b",
        r"\bwhat is the ratio\b",
        r"\bwhat is the following value\b",
        r"^express\b(?! your answer).{0,80}\b(?:fraction|decimal)\b",
        r"\bwhat is the (?:largest|smallest|greatest|least) possible value of\b",
        r"\b(?:smallest|largest|minimum|maximum) possible (?:real )?value\b",
        r"\bfind\b.{0,30}\$?\([^)]*\)\s*\^",
        r"\bhow many (?:nonzero )?terms\b",
        r"\bin terms of\b",
        r"\bwhat is\b.{0,40}\\cdot",
        r"\bpositive difference between\b",
        r"\bcan be written in the form\b",
        r"\bhalf of the absolute value\b",
        r"\bfor all real numbers\b.{0,100}\bfind\b",
        r"\bdefine\b.{0,100}\bfind\b",
        r"\bmaximum value of\b",
        r"\bminimum value of\b",
        r"\bwhat is\b.{0,40}\\cdot",
        r"\bwhat is\b.{0,40}\\clubsuit",
    ]
    add("expression", _matches(text, expression_patterns))

    if _has(text, r"\\log") and not has_equals:
        add("expression", ["logarithmic expression"])

    if _has(text, r"\\lfloor|\\lceil") and not has_equals:
        add("expression", ["floor/ceiling expression"])

    value_expression_pattern = r"\b(?:find|what is) (?:the )?value of\b"
    value_of_term = r"\bvalue of (?:the )?\d+(?:st|nd|rd|th) term\b"
    if (
        _has(text, value_expression_pattern)
        and not _has(text, value_of_single_variable)
        and not _has(text, value_of_term)
    ):
        add("expression", ["value of an expression"])

    if not evidence:
        add("other", ["no specialized label matched"])

    ordered = [label for label in LABELS if label in evidence]
    return ordered, {label: evidence[label] for label in ordered}


def classify_multilabel(problem):
    labels, _ = classify_with_evidence(problem)
    return labels


def _label_set(value):
    if pd.isna(value):
        return set()
    return {part.strip() for part in str(value).split(",") if part.strip()}


def main():
    parser = argparse.ArgumentParser(
        description="Phân loại multi-label cho algebra_train.csv"
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--compare-with",
        type=Path,
        default=OLD_OUTPUT,
        help="File multi-label cũ để so sánh (mặc định: bản v1)",
    )
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    if "problem" not in df.columns:
        raise ValueError("File input phải có cột 'problem'.")

    results = df["problem"].apply(classify_with_evidence)
    df["labels"] = results.apply(lambda item: ",".join(item[0]))

    label_counts = {
        label: int(df["labels"].str.split(",").apply(
            lambda labels: label in labels
        ).sum())
        for label in LABELS
    }

    print("=== LABEL COUNTS (v2) ===")
    for label in LABELS:
        print(f"{label:18s} {label_counts[label]:4d}")

    print("\n=== LABEL PERCENTAGE (v2) ===")
    for label in LABELS:
        print(f"{label:18s} {label_counts[label] / len(df) * 100:6.2f}%")

    label_lengths = df["labels"].str.split(",").str.len()
    print("\n=== MULTI-LABEL STATISTICS (v2) ===")
    print("Total questions:", len(df))
    print("Average labels per question:", round(label_lengths.mean(), 2))
    print("Questions with multiple labels:", int((label_lengths > 1).sum()))
    print("Questions with one label:", int((label_lengths == 1).sum()))
    print("Questions with 'other':", label_counts["other"])

    if args.compare_with.exists():
        old = pd.read_csv(args.compare_with)
        if len(old) == len(df) and "labels" in old.columns:
            old_sets = old["labels"].apply(_label_set)
            new_sets = df["labels"].apply(_label_set)
            changed = old_sets != new_sets
            print("\n=== SO SÁNH VỚI BẢN CŨ ===")
            print("Số câu đổi nhãn:", int(changed.sum()))
            for label in LABELS:
                old_count = int(old_sets.apply(
                    lambda labels: label in labels
                ).sum())
                delta = label_counts[label] - old_count
                if delta:
                    print(f"{label:18s} {old_count:4d} -> "
                          f"{label_counts[label]:4d} ({delta:+d})")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"\nSaved: {args.output}")


if __name__ == "__main__":
    main()

