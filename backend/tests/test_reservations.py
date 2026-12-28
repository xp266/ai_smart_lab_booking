"""Reservation regression tests using an isolated in-memory database."""

import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

import test_config  # noqa: F401 -- configure settings before importing the app
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.reservation import router
from app.common.exceptions import (
    BusinessException,
    business_exception_handler,
    validation_exception_handler,
)
from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models import Base
from app.models.ai import AiConversation, AiMessage, AiReservationForm
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.ai import ChatRequest, ReservationFormSubmitRequest
from app.schemas.reservation import (
    AuditReservationRequest,
    ReservationAvailabilityRequest,
    ReservationCreateRequest,
)
from app.services import agent_tools, reservation_form_service, reservation_service


class ReservationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.db = self.session_factory()
        self.student = User(
            username="student",
            name="预约人",
            role="student",
            email="student@example.test",
            password="test",
        )
        self.other = User(
            username="other",
            name="其他人",
            role="student",
            email="other@example.test",
            password="test",
        )
        self.admin = User(
            username="admin",
            name="管理员",
            role="admin",
            email="admin@example.test",
            password="test",
        )
        self.lab = Lab(name="人工智能实验室", open_time="08:00", close_time="20:00")
        self.db.add_all([self.student, self.other, self.admin, self.lab])
        await self.db.flush()
        self.equipment = Equipment(lab_id=self.lab.id, name="GPU 训练服务器")
        self.second_equipment = Equipment(lab_id=self.lab.id, name="其他设备")
        self.db.add_all([self.equipment, self.second_equipment])
        await self.db.commit()
        self.date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        self.actor = self.student
        app = FastAPI()
        app.include_router(router)
        app.add_exception_handler(BusinessException, business_exception_handler)
        app.add_exception_handler(RequestValidationError, validation_exception_handler)

        async def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_user] = lambda: self.actor
        self.client = AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.db.close()
        await self.engine.dispose()

    def query(self, **changes):
        values = dict(
            lab_id=self.lab.id,
            equipment_id=self.equipment.id,
            date=self.date,
            start_time="10:00",
            end_time="12:00",
        )
        return ReservationAvailabilityRequest(**(values | changes))

    async def add_booking(self, **changes):
        values = dict(
            user_id=self.other.id,
            lab_id=self.lab.id,
            equipment_id=self.equipment.id,
            date=self.date,
            start_time="10:00",
            end_time="12:00",
            remark="其他用户的私人备注",
            status=0,
        )
        item = Reservation(**(values | changes))
        self.db.add(item)
        await self.db.commit()
        return item

    async def test_other_users_pending_and_approved_bookings_block_slot(self):
        for status in (0, 1):
            with self.subTest(status=status):
                item = await self.add_booking(status=status)
                result = await reservation_service.get_reservation_availability(
                    self.db, self.query()
                )
                self.assertFalse(result.is_available)
                self.assertEqual(len(result.conflicts), 1)
                with self.assertRaisesRegex(BusinessException, "该时段已预约"):
                    await reservation_service.validate_reservation(
                        self.db,
                        ReservationCreateRequest(
                            **self.query().model_dump(), remark="训练模型"
                        ),
                    )
                await self.db.delete(item)
                await self.db.commit()

    async def test_rejected_and_cancelled_bookings_do_not_block(self):
        for status in (2, 3):
            await self.add_booking(status=status)
        result = await reservation_service.get_reservation_availability(
            self.db, self.query()
        )
        self.assertTrue(result.is_available)
        self.assertEqual(result.busy_slots, [])

    async def test_adjacent_slots_do_not_overlap(self):
        await self.add_booking()
        for start, end in (("08:00", "10:00"), ("12:00", "14:00")):
            with self.subTest(start=start):
                result = await reservation_service.get_reservation_availability(
                    self.db, self.query(start_time=start, end_time=end)
                )
                self.assertTrue(result.is_available)

    async def test_labs_and_different_equipment_have_independent_schedules(self):
        await self.add_booking()
        for equipment_id in (None, self.second_equipment.id):
            result = await reservation_service.get_reservation_availability(
                self.db, self.query(equipment_id=equipment_id)
            )
            self.assertTrue(result.is_available)
        await self.add_booking(equipment_id=None)
        result = await reservation_service.get_reservation_availability(
            self.db, self.query(equipment_id=None)
        )
        self.assertFalse(result.is_available)

    async def test_available_slots_merge_overlaps_and_respect_opening_hours(self):
        for start, end in (
            ("10:00", "12:00"),
            ("11:00", "13:00"),
            ("13:00", "14:00"),
            ("17:00", "18:00"),
        ):
            await self.add_booking(start_time=start, end_time=end)
        result = await reservation_service.get_reservation_availability(
            self.db, self.query(start_time=None, end_time=None)
        )
        self.assertEqual(
            [(slot.start_time, slot.end_time) for slot in result.available_slots],
            [("08:00", "10:00"), ("14:00", "17:00"), ("18:00", "20:00")],
        )
        self.assertIsNone(result.is_available)

    async def test_query_and_creation_share_time_and_resource_validation(self):
        cases = [
            dict(start_time="10:00", end_time="10:00"),
            dict(start_time="12:00", end_time="10:00"),
            dict(start_time="07:00"),
            dict(end_time="21:00"),
            dict(date="2000-01-01"),
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                query = self.query(**changes)
                result = await reservation_service.get_reservation_availability(
                    self.db, query
                )
                self.assertFalse(result.is_available)
                with self.assertRaises(BusinessException) as error:
                    await reservation_service.validate_reservation(
                        self.db,
                        ReservationCreateRequest(
                            **query.model_dump(), remark="训练模型"
                        ),
                    )
                self.assertEqual(error.exception.message, result.reason)
        self.equipment.status = 0
        with self.assertRaisesRegex(BusinessException, "维修"):
            await reservation_service.get_reservation_availability(
                self.db, self.query()
            )

    async def test_long_remark_survives_create_list_and_detail(self):
        remark = "训练模型\n" * 400
        response = await self.client.post(
            "/api/reservation", json={**self.query().model_dump(), "remark": remark}
        )
        self.assertEqual(response.status_code, 200, response.text)
        page = (await self.client.get("/api/reservation/list")).json()["data"]
        item = page["list"][0]
        self.assertEqual(item["remark"], remark.strip())
        detail = await self.client.get(f"/api/reservation/{item['id']}")
        self.assertEqual(detail.json()["data"]["remark"], remark.strip())
        self.assertIsNotNone(detail.json()["data"]["create_time"])

    async def test_approval_and_rejection_reason_are_visible_to_owner(self):
        for status in (1, 2):
            with self.subTest(status=status):
                item = await self.add_booking(user_id=self.student.id)
                self.actor = self.admin
                reason = "请补充实验方案\n确认设备使用要求" * 40
                response = await self.client.put(
                    f"/api/reservation/{item.id}/audit",
                    json={"status": status, "audit_reason": f"  {reason}  "},
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.actor = self.student
                detail = (await self.client.get(f"/api/reservation/{item.id}")).json()[
                    "data"
                ]
                self.assertEqual(detail["audit_reason"], reason)
                self.assertEqual(detail["status"], status)
                self.assertIsNotNone(detail["audited_at"])
                self.actor = self.admin
                repeated = await self.client.put(
                    f"/api/reservation/{item.id}/audit", json={"status": status}
                )
                self.assertEqual(repeated.status_code, 400)

    async def test_details_require_owner_or_admin_and_audit_requires_admin(self):
        item = await self.add_booking()
        response = await self.client.get(f"/api/reservation/{item.id}")
        self.assertEqual(response.status_code, 403)
        response = await self.client.put(
            f"/api/reservation/{item.id}/audit",
            json={"status": 2, "audit_reason": "拒绝"},
        )
        self.assertEqual(response.status_code, 403)
        self.actor = self.admin
        response = await self.client.get(f"/api/reservation/{item.id}")
        self.assertEqual(response.status_code, 200)
        response = await self.client.get("/api/reservation/9999")
        self.assertEqual(response.status_code, 404)

    async def test_availability_api_has_no_private_booking_information(self):
        await self.add_booking(audit_reason="私人审批意见")
        response = await self.client.get(
            "/api/reservation/availability",
            params=self.query().model_dump(exclude_none=True),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["data"]["is_available"])
        for private in ("user_id", "user_name", "remark", "audit_reason", "私人"):
            self.assertNotIn(private, response.text)

    async def test_invalid_availability_parameters_return_422(self):
        for changes in (
            dict(date="2026-02-30"),
            dict(start_time="25:00"),
            dict(end_time=None),
        ):
            params = self.query().model_dump() | changes
            params = {key: value for key, value in params.items() if value is not None}
            response = await self.client.get(
                "/api/reservation/availability", params=params
            )
            self.assertEqual(response.status_code, 422, response.text)

    async def test_ai_can_query_conflicts_without_remark_and_preserves_long_remark(
        self,
    ):
        await self.add_booking()
        tools = {
            item.name: item for item in agent_tools.build_tools(self.session_factory)
        }
        result = json.loads(
            await tools["check_reservation_availability"].ainvoke(
                self.query().model_dump()
            )
        )
        self.assertTrue(result["ok"])
        self.assertFalse(result["is_available"])
        self.assertTrue(result["available_slots"])
        remark = "模型训练计划\n" * 250
        payload = {
            **self.query(start_time="14:00", end_time="16:00").model_dump(),
            "remark": remark,
        }
        form = json.loads(await tools["create_reservation_form"].ainvoke(payload))
        self.assertTrue(form["ok"], form)
        self.assertEqual(form["form"]["remark"], remark.strip())
        oversized = json.loads(
            await tools["create_reservation_form"].ainvoke(
                payload | {"remark": "长" * 2001}
            )
        )
        self.assertFalse(oversized["ok"])

    async def test_final_submit_rechecks_availability(self):
        query = self.query()
        first = await reservation_service.get_reservation_availability(self.db, query)
        self.assertTrue(first.is_available)
        await self.add_booking()
        response = await self.client.post(
            "/api/reservation", json={**query.model_dump(), "remark": "训练模型"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("该时段已预约", response.json()["message"])

    async def test_today_available_slots_exclude_elapsed_time(self):
        now = datetime(2030, 1, 1, 15, 30)
        await self.add_booking(date="2030-01-01", start_time="17:00", end_time="18:00")
        with patch("app.services.reservation_service.business_now") as clock:
            clock.return_value = now
            result = await reservation_service.get_reservation_availability(
                self.db, self.query(date="2030-01-01", start_time=None, end_time=None)
            )
        self.assertEqual(
            [(slot.start_time, slot.end_time) for slot in result.available_slots],
            [("15:30", "17:00"), ("18:00", "20:00")],
        )

    async def add_ai_form(self, remark):
        conversation = AiConversation(user_id=self.student.id, title="测试预约")
        self.db.add(conversation)
        await self.db.flush()
        message = AiMessage(
            conversation_id=conversation.id, role="assistant", content="请确认预约卡片"
        )
        self.db.add(message)
        await self.db.flush()
        form = AiReservationForm(
            conversation_id=conversation.id,
            message_id=message.id,
            user_id=self.student.id,
            lab_name=self.lab.name,
            equipment_name=self.equipment.name,
            **self.query().model_dump(),
            remark=remark,
        )
        self.db.add(form)
        await self.db.commit()
        return form

    async def test_ai_card_submission_preserves_2000_character_remark(self):
        remark = "训练模型\n" * 399 + "验证计划。"
        form = await self.add_ai_form(remark)
        result = await reservation_form_service.submit_reservation_form(
            self.db,
            self.student,
            form.id,
            ReservationFormSubmitRequest(**self.query().model_dump(), remark=remark),
        )
        self.assertEqual(result.form.status, 1)
        self.assertEqual(result.form.remark, remark)
        reservation = await self.db.get(Reservation, result.form.reservation_id)
        self.assertEqual(reservation.remark, remark)
        self.assertEqual(len(result.messages), 2)
        with self.assertRaisesRegex(BusinessException, "已提交"):
            await reservation_form_service.submit_reservation_form(
                self.db,
                self.student,
                form.id,
                ReservationFormSubmitRequest(
                    **self.query().model_dump(), remark=remark
                ),
            )

    async def test_ai_card_remains_editable_if_another_user_books_before_submit(self):
        form = await self.add_ai_form("训练模型")
        form_id = form.id
        await self.add_booking()
        with self.assertRaisesRegex(BusinessException, "该时段已预约"):
            await reservation_form_service.submit_reservation_form(
                self.db,
                self.student,
                form_id,
                ReservationFormSubmitRequest(
                    **self.query().model_dump(), remark="训练模型"
                ),
            )
        await self.db.refresh(form)
        self.assertEqual(form.status, 0)
        self.assertIsNone(form.reservation_id)

    def test_remark_and_audit_reason_limits_and_optional_reason(self):
        ChatRequest(content="预约信息和资源名称" * 20 + "长" * 2000, source_form_id=1)
        payload = {**self.query().model_dump(), "remark": "长" * 2000}
        self.assertEqual(len(ReservationFormSubmitRequest(**payload).remark), 2000)
        for schema in (ReservationCreateRequest, ReservationFormSubmitRequest):
            with self.assertRaises(ValidationError):
                schema(**(payload | {"remark": "长" * 2001}))
            with self.assertRaises(ValidationError):
                schema(**(payload | {"remark": "  \n  "}))
        self.assertIsNone(
            AuditReservationRequest(status=2, audit_reason="  ").audit_reason
        )
        with self.assertRaises(ValidationError):
            AuditReservationRequest(status=2, audit_reason="长" * 2001)


if __name__ == "__main__":
    unittest.main()
