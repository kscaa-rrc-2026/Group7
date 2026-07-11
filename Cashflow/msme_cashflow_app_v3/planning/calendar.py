from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True, slots=True)
class PlanningCalendar:
    as_of_date: date
    daily_horizon_days: int = 60
    weekly_horizon_weeks: int = 13
    monthly_horizon_months: int = 12

    def daily_dates(self) -> pd.DatetimeIndex:
        return pd.date_range(self.as_of_date, periods=self.daily_horizon_days, freq="D")

    def weekly_dates(self) -> pd.DatetimeIndex:
        return pd.date_range(self.as_of_date, periods=self.weekly_horizon_weeks, freq="7D")

    def monthly_dates(self) -> pd.DatetimeIndex:
        return pd.date_range(
            pd.Timestamp(self.as_of_date).to_period("M").to_timestamp(),
            periods=self.monthly_horizon_months,
            freq="MS",
        )

    def summary(self) -> dict[str, object]:
        return {
            "as_of_date": self.as_of_date,
            "daily_end_date": self.daily_dates()[-1].date(),
            "weekly_end_date": self.weekly_dates()[-1].date(),
            "monthly_end_date": self.monthly_dates()[-1].date(),
        }
