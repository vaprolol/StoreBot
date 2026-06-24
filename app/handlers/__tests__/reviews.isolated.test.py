"""
ISOLATED Unit Test for reviews.py
Target: app/handlers/reviews.py
Session: ses_current

WARNING: THIS FILE WILL BE DELETED AFTER TEST PASSES
Test code preserved in: .opencode/unit-tests/
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from aiogram.types import InlineKeyboardMarkup


class TestPluralizeReview:
    """Test the _pluralize_review helper function."""

    def test_singular(self):
        """1 review -> 'отзыв'."""
        from app.handlers.reviews import _pluralize_review
        assert _pluralize_review(1) == "отзыв"
        assert _pluralize_review(21) == "отзыв"
        assert _pluralize_review(31) == "отзыв"

    def test_plural_few(self):
        """2-4 reviews -> 'отзыва'."""
        from app.handlers.reviews import _pluralize_review
        assert _pluralize_review(2) == "отзыва"
        assert _pluralize_review(3) == "отзыва"
        assert _pluralize_review(4) == "отзыва"
        assert _pluralize_review(22) == "отзыва"
        assert _pluralize_review(34) == "отзыва"

    def test_plural_many(self):
        """5-20 reviews -> 'отзывов'."""
        from app.handlers.reviews import _pluralize_review
        assert _pluralize_review(5) == "отзывов"
        assert _pluralize_review(10) == "отзывов"
        assert _pluralize_review(11) == "отзывов"
        assert _pluralize_review(20) == "отзывов"
        assert _pluralize_review(25) == "отзывов"
        assert _pluralize_review(100) == "отзывов"

    def test_zero_reviews(self):
        """0 reviews -> 'отзывов'."""
        from app.handlers.reviews import _pluralize_review
        assert _pluralize_review(0) == "отзывов"


class TestReviewRatingKb:
    """Test the review_rating_kb keyboard builder."""

    def test_returns_inline_keyboard_markup(self):
        """review_rating_kb should return an InlineKeyboardMarkup."""
        from app.handlers.reviews import review_rating_kb
        kb = review_rating_kb("test_product")
        assert isinstance(kb, InlineKeyboardMarkup)

    def test_has_six_buttons(self):
        """5 star buttons + 1 skip button = 6 total."""
        from app.handlers.reviews import review_rating_kb
        kb = review_rating_kb("test_product")
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 6

    def test_star_buttons_have_ratings(self):
        """Star buttons should have rating 1-5 in callback data."""
        from app.handlers.reviews import review_rating_kb
        kb = review_rating_kb("test_product")
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        # First 5 buttons are star buttons
        star_buttons = buttons[:5]
        for i, btn in enumerate(star_buttons):
            assert f'"rating": {i + 1}' in btn.callback_data or f'"rating":{i+1}' in btn.callback_data
            assert "test_product" in btn.callback_data

    def test_skip_button_present(self):
        """Last button should be skip."""
        from app.handlers.reviews import review_rating_kb
        kb = review_rating_kb("test_product")
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        skip_btn = buttons[-1]
        assert "skip" in skip_btn.callback_data


class TestReviewTextKb:
    """Test the review_text_kb keyboard builder."""

    def test_returns_inline_keyboard_markup(self):
        """review_text_kb should return an InlineKeyboardMarkup."""
        from app.handlers.reviews import review_text_kb
        kb = review_text_kb("test_product")
        assert isinstance(kb, InlineKeyboardMarkup)

    def test_has_two_buttons(self):
        """Write review + skip = 2 buttons."""
        from app.handlers.reviews import review_text_kb
        kb = review_text_kb("test_product")
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 2

    def test_buttons_have_correct_actions(self):
        """Buttons should have 'text' and 'skip' actions."""
        from app.handlers.reviews import review_text_kb
        kb = review_text_kb("test_product")
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert "text" in buttons[0].callback_data
        assert "skip" in buttons[1].callback_data


class TestShowProductRating:
    """Test the show_product_rating function with mocked storage."""

    @pytest.mark.asyncio
    async def test_no_reviews(self):
        """Should return empty string when no reviews."""
        with patch("app.handlers.reviews.storage") as mock_storage:
            mock_storage.get_product_rating = AsyncMock(return_value=(0.0, 0))
            from app.handlers.reviews import show_product_rating
            result = await show_product_rating("test_product")
            assert result == ""

    @pytest.mark.asyncio
    async def test_has_reviews(self):
        """Should return formatted string when reviews exist."""
        with patch("app.handlers.reviews.storage") as mock_storage:
            mock_storage.get_product_rating = AsyncMock(return_value=(4.2, 15))
            from app.handlers.reviews import show_product_rating
            result = await show_product_rating("test_product")
            assert "⭐️" in result
            assert "4.2" in result
            assert "15" in result
            assert "отзывов" in result

    @pytest.mark.asyncio
    async def test_single_review_format(self):
        """Should use singular 'отзыв' for 1 review."""
        with patch("app.handlers.reviews.storage") as mock_storage:
            mock_storage.get_product_rating = AsyncMock(return_value=(5.0, 1))
            from app.handlers.reviews import show_product_rating
            result = await show_product_rating("test_product")
            assert "1 отзыв" in result
