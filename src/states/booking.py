from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    """Состояния для сценария записи клиента.
    
    Каждое состояние соответствует одному шагу в процессе записи.
    Бот переходит от одного состояния к другому по мере заполнения данных.
    
    Цепочка состояний:
        service → phone → date → time → (запись сохраняется)
    
    После успешной записи состояние сбрасывается (state.clear()).
    """
    
    service = State()
    
    phone = State()
    
    date = State()
    
    time = State()