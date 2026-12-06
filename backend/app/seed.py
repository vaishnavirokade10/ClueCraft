"""Seed topics and the 15 curated problems when the tables are empty."""
from .models import Problem, Topic, jdump
from .problems_data import TOPICS, get_problems


def seed_if_empty(db):
    if db.query(Topic).count() == 0:
        for name, desc, order in TOPICS:
            db.add(Topic(name=name, description=desc, sort_order=order))
        db.commit()
    if db.query(Problem).count() == 0:
        topics = {t.name: t.id for t in db.query(Topic).all()}
        for p in get_problems():
            db.add(Problem(
                topic_id=topics[p["topic"]], title=p["title"], difficulty=p["difficulty"],
                short_description=p["short_description"], description=p["description"],
                sample_input=p["sample_input"], sample_output=p["sample_output"],
                constraints=p["constraints"], learning_objectives=jdump(p["learning_objectives"]),
                required_concepts=jdump(p["required_concepts"]), starter_code=p["starter_code"],
                expected_solution=p["expected_solution"], evaluation_guidance=p["evaluation_guidance"],
                solution_explanation=p["solution_explanation"], sort_order=p["sort_order"]))
        db.commit()
