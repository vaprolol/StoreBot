from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    """FSM states for admin workflow."""

    # Add product
    add_product_category = State()
    add_product_title = State()
    add_product_description = State()
    add_product_price = State()
    add_product_photo = State()

    # Delete product
    delete_product_select = State()
    delete_product_confirm = State()

    # Change price
    change_price_select = State()
    change_price_new_value = State()
