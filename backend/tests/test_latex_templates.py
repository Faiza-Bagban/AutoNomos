from app.core.latex_templates import TEMPLATES, select_template


def test_select_template_matches_ieee():
    assert select_template("IEEE Transactions on Networking") == TEMPLATES["ieee"]


def test_select_template_matches_springer_by_publisher_name():
    assert select_template("Springer Machine Learning") == TEMPLATES["springer"]


def test_select_template_matches_springer_by_lncs_acronym():
    assert select_template("Some Workshop, LNCS") == TEMPLATES["springer"]


def test_select_template_matches_elsevier_by_journal_name():
    assert select_template("Neurocomputing") == TEMPLATES["elsevier"]


def test_select_template_is_case_insensitive():
    assert select_template("neurocomputing") == TEMPLATES["elsevier"]


def test_select_template_falls_back_to_generic_for_unknown_journal():
    template = select_template("Journal of Extremely Obscure Studies")
    assert template == TEMPLATES["generic"]
    assert template.is_fallback is True


def test_select_template_falls_back_to_generic_for_empty_string():
    assert select_template("") == TEMPLATES["generic"]


def test_all_bundled_files_exist_on_disk():
    from app.core.latex_templates import template_files_dir

    for template in TEMPLATES.values():
        directory = template_files_dir(template)
        for filename in template.bundled_files:
            assert (directory / filename).is_file(), f"missing {directory / filename}"
