from ai_engine.geometry.parser import GeometryParser
from ai_engine.geometry.solvers.multistep import GeometrySolver


def _solve(text):
    p = GeometryParser().parse(text)
    sol = GeometrySolver().solve(p)
    return p, sol


def test_task072_candidate_a_median_to_hypotenuse():
    # TASK 07.2 evidence: 3035
    text = r"Một tam giác vuông có độ dài cạnh là 8 và 15 đơn vị. Tìm độ dài, tính bằng đơn vị, của đường trung tuyến đến cạnh đối diện. Hãy biểu thị câu trả lời của bạn dưới dạng phân số thông thường."
    p, sol = _solve(text)
    assert sol.status == "solved"
    assert sol.method == "right_triangle_median_hypotenuse"
    assert sol.final_answer in {"17/2", "17/2 độ", "17/2 đơn vị"}


def test_task072_candidate_a_inradius_heron():
    # TASK 07.2 evidence: 3218
    text = r"Bán kính của đường tròn nội tiếp tam giác $ABC$ là bao nhiêu nếu $AB = 12, AC=14, BC=16$? Hãy biểu thị câu trả lời dưới dạng đơn giản nhất với căn thức."
    p, sol = _solve(text)
    assert sol.status == "solved"
    assert sol.method == "triangle_inradius_heron"
    assert "sqrt(15)" in sol.final_answer.replace(" ", "")


def test_task072_candidate_a_centroid_median():
    # TASK 07.2 evidence: 3188
    text = r"Chúng ta có một tam giác vuông $\triangle ABC$ trong đó các cạnh $AB$ và $BC$ có độ dài $6$ và $3\sqrt{3},$ tương ứng. Các trung tuyến $AM$ và $CN$ gặp nhau tại điểm $P.$ Độ dài của $CP$ là bao nhiêu?"
    p, sol = _solve(text)
    assert sol.status == "solved"
    assert sol.method == "triangle_centroid_median"
    assert sol.final_answer.strip() == "4"


def test_candidate_a_does_not_guess_without_right_triangle_median_target():
    # Guard: same numbers but asking for area should not return median.
    text = r"Một tam giác vuông có độ dài cạnh là 8 và 15 đơn vị. Tính diện tích tam giác."
    p, sol = _solve(text)
    assert sol.method != "right_triangle_median_hypotenuse"
