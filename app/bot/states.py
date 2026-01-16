from aiogram.fsm.state import State, StatesGroup


class ShiftStartStates(StatesGroup):
    waiting_for_object = State()
    waiting_for_location = State()
    waiting_for_video = State()


class ShiftEndStates(StatesGroup):
    waiting_for_location = State()
    waiting_for_video = State()


class AdminStates(StatesGroup):
    adding_object_name = State()
    adding_object_address = State()
    adding_object_location = State()
    adding_worker_user_id = State()
    export_report_period = State()