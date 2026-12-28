"""Regression coverage for state races, time rules and stream persistence."""

import asyncio
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import test_config  # noqa: F401
from langchain_core.messages import AIMessageChunk
from pydantic import ValidationError
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.common.exceptions import BusinessException
from app.models import Base
from app.models.ai import AiMessage, AiUsageLog
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.ai import ChatRequest
from app.schemas.lab import LabCreateRequest, LabUpdateRequest
from app.schemas.reservation import ReservationCreateRequest
from app.services import (
    agent_service,
    agent_tools,
    ai_usage_service,
    equipment_service,
    lab_service,
    reservation_service,
    user_service,
)
from app.utils.datetime_utils import local_date_to_utc_naive, to_local_str


class ConsistencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")

        @event.listens_for(self.engine.sync_engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.db = self.factory()
        self.user = User(
            username="student",
            email="student@example.test",
            name="Student",
            password="unused",
            role="student",
        )
        self.admin = User(
            username="admin",
            email="admin@example.test",
            name="Admin",
            password="unused",
            role="admin",
        )
        self.lab = Lab(name="Test lab", open_time="08:00", close_time="20:00")
        self.db.add_all([self.user, self.admin, self.lab])
        await self.db.flush()
        self.equipment = Equipment(name="Test equipment", lab_id=self.lab.id)
        self.db.add(self.equipment)
        await self.db.commit()
        self.user_id, self.lab_id = self.user.id, self.lab.id
        self.payload = ReservationCreateRequest(
            lab_id=self.lab.id,
            equipment_id=self.equipment.id,
            date=(datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d"),
            start_time="10:00",
            end_time="11:00",
            remark="Test purpose",
        )

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()

    async def add_booking(self):
        booking = Reservation(user_id=self.user.id, **self.payload.model_dump())
        self.db.add(booking)
        await self.db.commit()
        return booking.id

    async def test_cancellation_cannot_overwrite_an_approval_after_its_read(self):
        booking_id = await self.add_booking()
        original_execute = self.db.execute
        raced = False

        async def race(statement, *args, **kwargs):
            nonlocal raced
            result = await original_execute(statement, *args, **kwargs)
            if statement.is_select and not raced:
                raced = True
                async with self.factory() as other:
                    await reservation_service.audit_reservation(
                        other, booking_id, 1, "Approved"
                    )
            return result

        with patch.object(self.db, "execute", side_effect=race):
            with self.assertRaises(BusinessException) as raised:
                await reservation_service.cancel_reservation(
                    self.db, self.user, booking_id
                )
        self.assertEqual(raised.exception.code, 409)
        stored = await self.db.get(Reservation, booking_id)
        self.assertEqual(stored.status, 1)
        self.assertEqual(stored.audit_reason, "Approved")

    async def test_audit_cannot_overwrite_a_cancellation_after_its_read(self):
        booking_id = await self.add_booking()
        original_execute = self.db.execute
        raced = False

        async def race(statement, *args, **kwargs):
            nonlocal raced
            result = await original_execute(statement, *args, **kwargs)
            if statement.is_select and not raced:
                raced = True
                async with self.factory() as other:
                    await reservation_service.cancel_reservation(
                        other, self.user, booking_id
                    )
            return result

        with patch.object(self.db, "execute", side_effect=race):
            with self.assertRaises(BusinessException) as raised:
                await reservation_service.audit_reservation(
                    self.db, booking_id, 1, "Approved"
                )
        self.assertEqual(raised.exception.code, 409)
        stored = await self.db.get(Reservation, booking_id)
        self.assertEqual(stored.status, 3)
        self.assertIsNone(stored.audited_at)

    def test_opening_times_are_normalized_and_invalid_times_rejected(self):
        valid = LabCreateRequest(name="Lab", open_time="9:00", close_time="20:00")
        self.assertEqual(valid.open_time, "09:00")
        for schema in (LabCreateRequest, LabUpdateRequest):
            for invalid in ("25:00", "9:0", "09:00:00", "bad", 900):
                with self.subTest(schema=schema, invalid=invalid):
                    with self.assertRaises(ValidationError):
                        schema(name="Lab", open_time=invalid)
            with self.assertRaises(ValidationError):
                schema(name="Lab", open_time="18:00", close_time="08:00")

    async def test_partial_lab_update_checks_existing_other_boundary(self):
        with self.assertRaisesRegex(BusinessException, "关闭时间"):
            await lab_service.update_lab(
                LabUpdateRequest(close_time="07:00"), self.lab_id, self.db
            )
        await self.db.refresh(self.lab)
        self.assertEqual(self.lab.close_time, "20:00")

    def test_usage_date_boundaries_use_business_timezone(self):
        self.assertEqual(
            local_date_to_utc_naive("2026-12-28"), datetime(2026, 12, 27, 16)
        )
        self.assertEqual(
            local_date_to_utc_naive("2026-12-28", next_day=True),
            datetime(2026, 12, 28, 16),
        )
        self.assertEqual(
            to_local_str(datetime(2026, 12, 27, 16)), "2026-12-28 00:00:00"
        )

    async def test_usage_filter_includes_whole_end_date_in_business_timezone(self):
        for index, created_at in enumerate(
            (
                datetime(2026, 12, 27, 15, 59, 59),
                datetime(2026, 12, 27, 16),
                datetime(2026, 12, 28, 15, 59, 59),
                datetime(2026, 12, 28, 16),
            )
        ):
            self.db.add(
                AiUsageLog(
                    request_id=f"date-boundary-{index}",
                    user_id=self.user_id,
                    username="student",
                    user_name="Student",
                    question="Test",
                    model="test",
                    status=1,
                    create_time=created_at,
                )
            )
        await self.db.commit()
        page = await ai_usage_service.get_usage_page_list(
            self.db, start_date="2026-12-28", end_date="2026-12-28"
        )
        stats = await ai_usage_service.get_usage_stats(
            self.db, start_date="2026-12-28", end_date="2026-12-28"
        )
        self.assertEqual(page.total, 2)
        self.assertEqual(stats.total_requests, 2)
        self.assertEqual(
            {item.request_id for item in page.list},
            {"date-boundary-1", "date-boundary-2"},
        )

    async def test_usage_filter_rejects_reversed_dates(self):
        with self.assertRaisesRegex(BusinessException, "结束日期"):
            await ai_usage_service.get_usage_page_list(
                self.db, start_date="2026-12-28", end_date="2026-12-27"
            )

    async def test_referenced_deletions_report_conflict_and_keep_history(self):
        booking_id = await self.add_booking()
        cases = (
            lambda: lab_service.delete_lab(self.lab.id, self.db),
            lambda: equipment_service.delete_equipment(self.equipment.id, self.db),
            lambda: user_service.delete_user(self.user.id, self.admin, self.db),
        )
        for delete in cases:
            with self.assertRaises(BusinessException) as raised:
                await delete()
            self.assertEqual(raised.exception.code, 409)
            await self.db.refresh(self.lab)
            await self.db.refresh(self.equipment)
            await self.db.refresh(self.user)
            await self.db.refresh(self.admin)
        self.assertIsNotNone(await self.db.get(Reservation, booking_id))

    async def run_stream(self, *, fail_saves=False):
        test = self

        class FakeAgent:
            async def astream_events(self, *args, **kwargs):
                test.assertFalse(test.db.in_transaction())
                yield {
                    "event": "on_chat_model_stream",
                    "run_id": "fake",
                    "data": {"chunk": AIMessageChunk(content="Test reply")},
                }

        with (
            patch.object(agent_service, "build_agent", return_value=FakeAgent()),
            patch.object(agent_service, "AsyncSessionLocal", self.factory),
            patch.object(
                agent_service.ai_chat_service,
                "save_assistant_message",
                side_effect=RuntimeError("storage unavailable"),
            )
            if fail_saves
            else patch.object(
                agent_service.ai_usage_service, "_estimate_cost", return_value=None
            ),
        ):
            return [
                item
                async for item in agent_service.stream_agent(
                    self.db, self.user, ChatRequest(content="Test question")
                )
            ]

    async def test_stream_releases_connection_and_saves_reply_and_usage(self):
        events = await self.run_stream()
        self.assertEqual(events[-1]["type"], "done")
        self.assertIn("message_id", events[-1])
        async with self.factory() as db:
            self.assertEqual(
                await db.scalar(select(func.count()).select_from(AiMessage)), 2
            )
            self.assertEqual(
                await db.scalar(select(func.count()).select_from(AiUsageLog)), 1
            )

    async def test_stream_reports_storage_failure_instead_of_done(self):
        with self.assertLogs(agent_service.logger, level="ERROR"):
            events = await self.run_stream(fail_saves=True)
        self.assertNotIn("done", [item["type"] for item in events])
        self.assertEqual(events[-1]["type"], "error")
        self.assertIn("保存失败", events[-1]["message"])

    async def test_usage_failure_still_commits_assistant_message(self):
        with patch.object(
            agent_service.ai_usage_service,
            "save_usage_log",
            new=AsyncMock(side_effect=RuntimeError("usage failed")),
        ):
            with self.assertLogs(agent_service.logger, level="ERROR"):
                events = await self.run_stream()
        self.assertEqual(events[-1]["type"], "done")
        async with self.factory() as db:
            self.assertEqual(
                await db.scalar(select(func.count()).select_from(AiMessage)), 2
            )

    async def test_parallel_tools_use_distinct_closed_sessions(self):
        sessions = []

        def factory():
            db = self.factory()
            sessions.append(db)
            return db

        tools = {item.name: item for item in agent_tools.build_tools(factory)}
        first, second = await asyncio.gather(
            tools["list_open_labs"].ainvoke({}),
            tools["list_lab_equipments"].ainvoke({"lab_id": self.lab_id}),
        )
        self.assertEqual(json.loads(first)["total"], 1)
        self.assertEqual(json.loads(second)["total"], 1)
        self.assertEqual(len(sessions), 2)
        self.assertIsNot(sessions[0], sessions[1])
        self.assertTrue(all(not db.in_transaction() for db in sessions))
