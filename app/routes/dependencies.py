"""Things routes can ask FastAPI for, such as a database session."""

import datetime as dt
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.connection import get_session
from app.predictions import service
from app.predictions.model_file import ModelReport, load_report
from app.predictions.service import CurrentModel

DatabaseSession = Annotated[Session, Depends(get_session)]
Report = Annotated[ModelReport, Depends(load_report)]


def get_current_model(session: DatabaseSession, report: Report) -> CurrentModel:
    return service.get_current_model(session, report.settings)


def get_today() -> dt.date:
    """Today in New York, because NBA game dates follow US Eastern time."""
    return dt.datetime.now(ZoneInfo("America/New_York")).date()


def get_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


Current = Annotated[CurrentModel, Depends(get_current_model)]
Today = Annotated[dt.date, Depends(get_today)]
Now = Annotated[dt.datetime, Depends(get_now)]
