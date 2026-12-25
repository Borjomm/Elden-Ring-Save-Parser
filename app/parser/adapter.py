import ctypes
import threading

from app.parser.models import CCharacterData, CCharacterSelection, CEventDelta
from app.parser.wrapper import CharacterData, CharacterSelection
from app.data.consts import LIVE_MEMORY_DLL_PATH, SAVEFILE_DLL_PATH, EVENT_POOL_SIZE

class ParserError(Exception):
    ...

class FileLockedError(ParserError):
    ...

# What init() of the live memory DLL returns, see InitResult in native/live_memory/compare.h
LIVE_INIT_OK = 0
LIVE_INIT_ERRORS = {
    1: "Could not find Elden Ring process.",
    2: "Live mode does not work while Easy AntiCheat is running.",
    3: "Could not open the Elden Ring process. If the game runs as administrator, this app has to as well.",
    4: "This version of Elden Ring is not supported by live mode.",
    5: "Elden Ring is still starting up, try again in a moment.",
}

class ParserAdapter:
    def __init__(self):
        self._lock = threading.RLock()
        self.parsed = False

        self._init_savefile_dll()
        self._init_live_dll()

        self.__temp = CCharacterData()
        self._present = CCharacterData()
        self._past = CCharacterData()
        
        
    def _init_savefile_dll(self):
        try:
            _parser_lib = ctypes.CDLL(SAVEFILE_DLL_PATH)
        except OSError as e:
            raise ImportError(f"Could not load the C parser library at '{SAVEFILE_DLL_PATH}'. Please ensure it is compiled and in the correct location. Error: {e}")
        self._update_data_func = _parser_lib.update_character_data
        self._update_data_func.argtypes = [ctypes.POINTER(CCharacterData), ctypes.c_wchar_p, ctypes.c_int, ctypes.c_int]
        self._update_data_func.restype = ctypes.c_int

    def _init_live_dll(self):
        try:
            self._live_lib = ctypes.CDLL(LIVE_MEMORY_DLL_PATH)
        except OSError as e:
            raise ImportError(f"Could not load the C parser library at '{LIVE_MEMORY_DLL_PATH}'. Please ensure it is compiled and in the correct location. Error: {e}")
        self.live_initialized = False
        self._live_lib.init.restype = ctypes.c_int
        self._live_lib.close.restype = None
        self._live_lib.parse_character_data.argtypes = [ctypes.POINTER(CCharacterData)]
        self._live_lib.parse_character_data.restype = ctypes.c_bool
        self._live_lib.get_deltas_avx.argtypes = [ctypes.POINTER(CEventDelta), ctypes.c_uint32, ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t]
        self._live_lib.get_deltas_avx.restype = ctypes.c_int

    def _update_data_save(self, filepath: str, character_slot: int, header_mode: bool = False) -> None:
        result = self._update_data_func(ctypes.byref(self.__temp), filepath, character_slot, header_mode)
        match result:
            case -1:
                raise FileLockedError("The file exists but cannot be opened (likely locked by Elden Ring)")
            case -2:
                raise ParserError("The file was opened, but the size or header is wrong")
            case -3:
                raise ParserError("The C library failed to allocate memory")
            case -4:
                raise ParserError(f"Save file not found: {filepath}")
            case 0 | 1:
                return
            case _:
                raise ParserError(f"Unknown C error: {result}")
    
    def load_headers_save(self, filepath: str) -> list[CharacterSelection]:
        with self._lock:
            self._update_data_save(filepath, 0, True)
            # Copy the entries: the next load overwrites __temp
            return [CharacterSelection(CCharacterSelection.from_buffer_copy(entry)) for entry in self.__temp.characterSelection]
        
    def load_character_save(self, filepath: str, character_slot: int) -> CharacterData:
        with self._lock:
            self._update_data_save(filepath, character_slot, False)
            return self.update_cache(CCharacterData.from_buffer_copy(self.__temp))

    def init_live(self) -> None:
        """Attaches to the game, raises a ParserError if that fails."""
        with self._lock:
            if self.live_initialized:
                return
            result = self._live_lib.init()
            if result != LIVE_INIT_OK:
                raise ParserError(LIVE_INIT_ERRORS.get(result, f"Unknown live mode error: {result}"))
            self.live_initialized = True

    def close_live(self) -> None:
        with self._lock:
            if self.live_initialized:
                self._live_lib.close()
                self.live_initialized = False

    def parse_character_data_live(self) -> CharacterData:
        with self._lock:
            self.init_live()
            
            success = self._live_lib.parse_character_data(ctypes.byref(self.__temp))
            if success:
                return self.update_cache(CCharacterData.from_buffer_copy(self.__temp))
            else:
                self.close_live()
                raise ParserError(f"Unable to read Elden Ring memory")

    def update_cache(self, new_data: CCharacterData):
        ctypes.memmove(ctypes.byref(self._past), ctypes.byref(self._present), ctypes.sizeof(CCharacterData))
        self._present = new_data
        self.parsed = True
        return CharacterData(new_data)

    def parse_deltas(self, delta_container: ctypes.Array[CEventDelta], num_deltas: int) -> int:
        """Returns the size of the delta array"""
        return self._live_lib.get_deltas_avx(delta_container, num_deltas, self._present.eventFlags, self._past.eventFlags, EVENT_POOL_SIZE)

    def get_present_past_containers(self) -> tuple[CCharacterData, CCharacterData]:
        if not self.parsed:
            raise ParserError("Live memory not parsed")
        return self._present, self._past




