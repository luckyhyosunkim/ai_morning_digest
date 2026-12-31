import unittest

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from api.schemas import PreferencesRequest

from database.preferences import read_preferences, request


class PreferenceTests(unittest.IsolatedAsyncioTestCase):
    def test_retired_source_is_filtered_on_read_and_rejected_on_write(self):
        row = dict(sources=["Hacker News", "Social media", "GitHub"], topics=["Space"],
                   delivery_time="07:00", evidence_level="balanced", timezone="UTC")
        saved = read_preferences(httpx.Response(200, json=[row]))
        self.assertEqual(saved.sources, ["Hacker News", "GitHub"])
        with self.assertRaises(ValidationError):
            PreferencesRequest.model_validate(row)

    def test_empty_preferences_are_expected_before_first_save(self):
        with self.assertRaises(HTTPException) as caught:
            read_preferences(httpx.Response(200, json=[]), allow_missing=True)
        self.assertEqual(caught.exception.status_code, 404)

    async def test_rejected_save_logs_constraint_without_private_data(self):
        def reject(_):
            return httpx.Response(400, json={
                "code": "23514",
                "message": 'new row violates check constraint "user_preferences_sources_check"',
                "details": "Failing row contains private-user-data",
            })

        async with httpx.AsyncClient(base_url="https://db.test", transport=httpx.MockTransport(reject)) as client:
            with self.assertLogs("database.preferences", level="ERROR") as logs:
                with self.assertRaises(HTTPException) as caught:
                    await request(client, "POST", "rest/v1/user_preferences", "private-token")
        self.assertEqual(caught.exception.status_code, 502)
        self.assertIn("code=23514, constraint=user_preferences_sources_check", logs.output[0])
        self.assertNotIn("private", str(logs.output))
        self.assertNotIn("private", caught.exception.detail)
