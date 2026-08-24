from PIL import Image

from maize_edge_ai.data.inventory import difference_hash, plantvillage_leaf_identifier


def test_difference_hash_is_stable() -> None:
    image = Image.new("RGB", (32, 32), "green")
    assert difference_hash(image) == difference_hash(image.copy())
    assert len(difference_hash(image)) == 16


def test_plantvillage_leaf_identifier_groups_copy_variants() -> None:
    original = "8063bae7___R.S_HL 8277.JPG"
    copy = "another-uuid___R.S_HL 8277 copy 2.jpg"

    assert plantvillage_leaf_identifier(original) == "r.s_hl 8277"
    assert plantvillage_leaf_identifier(copy) == "r.s_hl 8277"
