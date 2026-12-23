import pytest
from alembic import command
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app.models import Contact, PipelineStage


def test_migration_matches_the_models(alembic_config):
    command.check(alembic_config)


def test_seven_default_stages(session):
    names = session.exec(select(PipelineStage.name).order_by(PipelineStage.position)).all()
    assert names == ["New", "Contacted", "Replied", "Demo", "Proposal", "Won", "Lost"]


@pytest.mark.parametrize("bad", [{"phone": "9876543210"}, {"email": "Mixed@Example.com"}])
def test_contacts_reject_unclean_values(session, bad):
    session.add(Contact(**bad))
    with pytest.raises(IntegrityError):
        session.commit()


def test_contact_phone_is_unique(session):
    session.add_all([Contact(phone="+10000000000"), Contact(phone="+10000000000")])
    with pytest.raises(IntegrityError):
        session.commit()


def test_migration_goes_down_and_up_again(alembic_config, session):
    session.close()
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
