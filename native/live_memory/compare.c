#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
#include <string.h>
#include <stdbool.h>
#include <immintrin.h>
#include "compare.h"
#include "char_data.h"

uintptr_t read_ptr(HANDLE h, uintptr_t addr) {
    uintptr_t val = 0;
    ReadProcessMemory(h, (LPCVOID)addr, &val, 8, NULL);
    return val;
}

uint32_t read_u32(HANDLE h, uintptr_t addr) {
    uint32_t val = 0;
    ReadProcessMemory(h, (LPCVOID)addr, &val, 4, NULL);
    return val;
}

uint8_t read_u8(HANDLE h, uintptr_t addr) {
    uint8_t val = 0;
    ReadProcessMemory(h, (LPCVOID)addr, &val, 1, NULL);
    return val;
}

DWORD get_pid(const char* process_name) {
    DWORD pid = 0;
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot != INVALID_HANDLE_VALUE) {
        PROCESSENTRY32 entry;
        entry.dwSize = sizeof(entry);
        if (Process32First(snapshot, &entry)) {
            do {
                if (_stricmp(entry.szExeFile, process_name) == 0) {
                    pid = entry.th32ProcessID;
                    break;
                }
            } while (Process32Next(snapshot, &entry));
        }
        CloseHandle(snapshot);
    }
    return pid;
}

static void build_reverse_map(void) {
    for (int i = 0; i < MAX_BLOCKS; i++) REVERSE_BLOCK[i] = UNMAPPED_EVENT;
    for (int i = 0; i < ER_BLOCK_COUNT; i++)
        REVERSE_BLOCK[ER_BLOCK_MAP[i].bit / BLOCK_BITS] = ER_BLOCK_MAP[i].id;
}

// Function to find the Base Address of a module within a process
uintptr_t get_module_base(DWORD pid, const char* module_name) {
    uintptr_t base_address = 0;
    // We take a snapshot of the modules (DLLs/EXE) loaded in the target PID
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
    if (snapshot != INVALID_HANDLE_VALUE) {
        MODULEENTRY32 entry;
        entry.dwSize = sizeof(entry);
        if (Module32First(snapshot, &entry)) {
            do {
                if (_stricmp(entry.szModule, module_name) == 0) {
                    base_address = (uintptr_t)entry.modBaseAddr;
                    break;
                }
            } while (Module32Next(snapshot, &entry));
        }
        CloseHandle(snapshot);
    }
    return base_address;
}

bool get_flags(HANDLE hProcess, uintptr_t poolBase) {
    if (!hProcess || !poolBase) return false;

    SIZE_T bytesRead;
    // This is the "Big Gulp" - one single read for the whole array
    if (ReadProcessMemory(hProcess, (LPCVOID)poolBase, EventFlags, POOL_SIZE, &bytesRead)) {
        return bytesRead == POOL_SIZE;
    }
    
    return false;
}

#define MAX_PATTERN_SIZE 32
#define READ_CHUNK_SIZE 0x100000

typedef struct {
    uint8_t bytes[MAX_PATTERN_SIZE];
    bool is_wildcard[MAX_PATTERN_SIZE];
    size_t size;
} Pattern;

static Pattern parse_pattern(const char* text) {
    Pattern pattern = {0};
    while (*text && pattern.size < MAX_PATTERN_SIZE) {
        if (*text == ' ') { text++; continue; }
        if (*text == '?') pattern.is_wildcard[pattern.size] = true;
        else pattern.bytes[pattern.size] = (uint8_t)strtoul(text, NULL, 16);
        pattern.size++;
        text += 2;
    }
    return pattern;
}

// Counts the matches and writes the position of the last one
static int find_pattern(const uint8_t* data, size_t size, const Pattern* pattern, size_t* position) {
    int matches = 0;
    for (size_t i = 0; i + pattern->size <= size; i++) {
        size_t j = 0;
        while (j < pattern->size && (pattern->is_wildcard[j] || data[i + j] == pattern->bytes[j])) j++;
        if (j == pattern->size) {
            *position = i;
            matches++;
        }
    }
    return matches;
}

// Finds a "mov reg, [rip+distance]" instruction in the game's code and returns the address that it reads.
// Returns 0 unless there is exactly one match.
static uintptr_t find_static_address(HANDLE h, uintptr_t base, const char* pattern_text) {
    IMAGE_DOS_HEADER dos;
    IMAGE_NT_HEADERS64 nt;
    if (!ReadProcessMemory(h, (LPCVOID)base, &dos, sizeof(dos), NULL) || dos.e_magic != IMAGE_DOS_SIGNATURE) return 0;
    if (!ReadProcessMemory(h, (LPCVOID)(base + dos.e_lfanew), &nt, sizeof(nt), NULL) || nt.Signature != IMAGE_NT_SIGNATURE) return 0;

    Pattern pattern = parse_pattern(pattern_text);
    uintptr_t sections = base + dos.e_lfanew + offsetof(IMAGE_NT_HEADERS64, OptionalHeader) + nt.FileHeader.SizeOfOptionalHeader;
    uintptr_t address = 0;
    int matches = 0;

    // The game has more than one .text section
    for (int i = 0; i < nt.FileHeader.NumberOfSections; i++) {
        IMAGE_SECTION_HEADER section;
        if (!ReadProcessMemory(h, (LPCVOID)(sections + i * sizeof(section)), &section, sizeof(section), NULL)) return 0;
        if (strncmp((const char*)section.Name, ".text", sizeof(section.Name)) != 0) continue;

        size_t size = section.Misc.VirtualSize;
        uintptr_t section_base = base + section.VirtualAddress;
        uint8_t* code = (uint8_t*)calloc(size, 1);
        if (!code) return 0;
        // Read in chunks, so that one unreadable page does not lose the whole section
        for (size_t offset = 0; offset < size; offset += READ_CHUNK_SIZE) {
            size_t chunk = size - offset < READ_CHUNK_SIZE ? size - offset : READ_CHUNK_SIZE;
            ReadProcessMemory(h, (LPCVOID)(section_base + offset), code + offset, chunk, NULL);
        }

        size_t position = 0;
        int section_matches = find_pattern(code, size, &pattern, &position);
        if (section_matches > 0) {
            int32_t distance; // Counted from the end of the 7 byte instruction
            memcpy(&distance, code + position + 3, sizeof(distance));
            address = section_base + position + 7 + distance;
        }
        matches += section_matches;
        free(code);
    }

    if (matches != 1) {
        printf("[compare.dll] Expected one match for pattern %s, found %d.\n", pattern_text, matches);
        return 0;
    }
    if (address < base || address >= base + nt.OptionalHeader.SizeOfImage) return 0;
    return address;
}

__declspec(dllexport) int init() {
    // Finding eldenring.exe
    printf("Initializing live view...\n");
    if (INIT) {return INIT_OK;}
    int result;
    DWORD ac_pid = get_pid(ANTICHEAT_NAME);
    if (ac_pid) { printf("[compare.dll] Unable to initialize with Easy AntiCheat running.\n"); return INIT_ANTICHEAT_RUNNING;}
    DWORD pid = get_pid(GAME_NAME);
    if (!pid) { printf("[compare.dll] Game not found.\n"); return INIT_GAME_NOT_FOUND; }
    HANDLE_BASE = get_module_base(pid, GAME_NAME);
    printf("Game base located at address %p\n", (void*)HANDLE_BASE);
    HPROCESS = OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, FALSE, pid);
    result = INIT_ACCESS_DENIED;
    if (!HPROCESS || !HANDLE_BASE) goto fail;
    // Finding the static addresses
    result = INIT_UNSUPPORTED_VERSION;
    uintptr_t virtual_memory_flag = find_static_address(HPROCESS, HANDLE_BASE, CSFD4VirtualMemoryFlagPattern);
    uintptr_t game_data_man = find_static_address(HPROCESS, HANDLE_BASE, GameDataManPattern);
    if (!virtual_memory_flag || !game_data_man) goto fail;
    printf("[compare.dll] CSFD4VirtualMemoryFlag at +0x%llX, GameDataMan at +0x%llX\n", virtual_memory_flag - HANDLE_BASE, game_data_man - HANDLE_BASE);
    result = INIT_GAME_NOT_READY; // The pointers below are empty until the game has started up
    // Event parsing pointers and setup
    uintptr_t v_mem_flag = read_ptr(HPROCESS, virtual_memory_flag);
    if (!v_mem_flag) goto fail;
    POOL_BASE = read_ptr(HPROCESS, v_mem_flag + 0x28);
    if (!get_flags(HPROCESS, POOL_BASE)) goto fail;
    memcpy(PastFlags, EventFlags, POOL_SIZE);
    // Item parsing pointers
    GAME_DATA_MAN = read_ptr(HPROCESS, game_data_man);
    if (!GAME_DATA_MAN) goto fail;
    PLAYER_GAME_DATA = read_ptr(HPROCESS, GAME_DATA_MAN + 0x8);
    if (!PLAYER_GAME_DATA) goto fail;
    EQUIP_INV_PLAYER  = read_ptr(HPROCESS, PLAYER_GAME_DATA + 0x5D0);
    EQUIP_INV_STORAGE = read_ptr(HPROCESS, PLAYER_GAME_DATA + 0x8D0);
    ALL_ITEMS = read_ptr(HPROCESS, GAME_DATA_MAN + 0x30);

    INIT = true;
    return INIT_OK;
fail:
    if (HPROCESS) CloseHandle(HPROCESS);
    HPROCESS = NULL;
    return result;
}

__declspec(dllexport) void close() {
    if (!INIT) {return;}
    INIT = false;
    CloseHandle(HPROCESS);
    printf("[compare.dll] Handle closed. Goodbye.\n");
}

uint32_t fast_reverse_map(uint32_t offset) {
    uint32_t block = offset / BLOCK_BITS;
    if (block >= MAX_BLOCKS || REVERSE_BLOCK[block] == UNMAPPED_EVENT) return UNMAPPED_EVENT;
    uint32_t idx = offset % BLOCK_BITS;
    return REVERSE_BLOCK[block] * BLOCK_BITS + (idx / 8) * 8 + (7 - idx % 8);
}

void print_timestamp() {
    SYSTEMTIME st;
    GetLocalTime(&st);
    printf("[%02d:%02d:%02d.%03d] - CHANGE DETECTED. Printing...\n", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
}

static bool read_all_items_record(uint32_t* out_array, uint32_t* out_count) {
    if (!INIT) return false;
    *out_count = 0; 

    uintptr_t entries_addr = ALL_ITEMS + 0x08;
    
    uint32_t max_entries = 7000; 
    // Now we allocate space for 7000 8-byte structs (56 KB)
    size_t block_size = max_entries * sizeof(LiveItemRecordEntry);

    LiveItemRecordEntry* temp_buffer = (LiveItemRecordEntry*)malloc(block_size);
    if (!temp_buffer) return false;
    bool ok = ReadProcessMemory(HPROCESS, (LPCVOID)entries_addr, temp_buffer, block_size, NULL);
    if (ok) {
        uint32_t valid_count = 0;
        
        for (uint32_t i = 0; i < max_entries; i++) {
            uint32_t item_id = temp_buffer[i].item_id;

            if (item_id == 0) {
                break; 
            }
            out_array[valid_count] = item_id;
            valid_count++;
        }
        
        *out_count = valid_count; 
    }

    free(temp_buffer);
    return ok;
}

void read_inventory_block(
    uintptr_t equip_inv_data, 
    int is_key_item, 
    uint32_t max_capacity, 
    uint32_t* out_count, 
    InventoryHeld* out_array
) {
    if (!equip_inv_data) {
        *out_count = 0;
        return;
    }
    memset(out_array, 0, sizeof(InventoryHeld) * max_capacity);

    // Calculate offsets based on Lua script logic: keyOffset = isKey * 0x10
    uintptr_t list_offset  = is_key_item ? 0x20 : 0x10;
    uintptr_t count_offset = is_key_item ? 0x28 : 0x18;

    // 1. Read the list pointer and the item count
    uintptr_t list_ptr = read_ptr(HPROCESS, equip_inv_data + list_offset);
    uint32_t item_count = read_u32(HPROCESS, equip_inv_data + count_offset);

    // Sanity check to prevent buffer overflows
    if (item_count > max_capacity) item_count = max_capacity;
    *out_count = item_count;

    if (!list_ptr || item_count == 0) return;

    // 2. Allocate a temporary buffer for the 24-byte RAM structs
    // Max capacity is 2688 * 24 = ~64 KB. Very fast to read!
    size_t block_size = max_capacity * sizeof(CRamInventoryItem);
    CRamInventoryItem* ram_buffer = (CRamInventoryItem*)malloc(block_size);
    if (!ram_buffer) return;

    // 3. Read the entire inventory array in ONE call
    ReadProcessMemory(HPROCESS, (LPCVOID)list_ptr, ram_buffer, block_size, NULL);

    // 4. Translate 24-byte RAM structs to 8-byte Python structs
    for (uint32_t i = 0; i < max_capacity; i++) {
        // Empty slot check
        if (ram_buffer[i].ga_item_handle == 0 || ram_buffer[i].raw_item_id == 0xFFFFFFFF) {
            out_array[i].gaHandle = 0;
            out_array[i].quantity = 0;
            continue;
        }

        out_array[i].gaHandle = ram_buffer[i].ga_item_handle;
        out_array[i].quantity = ram_buffer[i].quantity;
    }

    free(ram_buffer);
}

bool parse_items(
    uint32_t* out_common_count, InventoryHeld* out_common_arr,
    uint32_t* out_key_count,    InventoryHeld* out_key_arr,
    uint32_t* out_storage_common_count, InventoryHeld* out_storage_common_arr,
    uint32_t* out_storage_key_count,    InventoryHeld* out_storage_key_arr
) {
    if (!INIT) return false;


    // Read Player Common Items (is_key = 0, capacity = 2688)
    read_inventory_block(EQUIP_INV_PLAYER, 0, 2688, out_common_count, out_common_arr);

    // Read Player Key Items (is_key = 1, capacity = 384)
    read_inventory_block(EQUIP_INV_PLAYER, 1, 384, out_key_count, out_key_arr);

    // Read Storage Common Items (is_key = 0, capacity = 1920)
    read_inventory_block(EQUIP_INV_STORAGE, 0, 1920, out_storage_common_count, out_storage_common_arr);

    // Read Storage Key Items (is_key = 1, capacity = 128)
    read_inventory_block(EQUIP_INV_STORAGE, 1, 128, out_storage_key_count, out_storage_key_arr);

    return true;
}



bool fill_flags(unsigned char *pool, size_t pool_size) {
    if (!INIT) return false;

    SIZE_T bytesRead;
    // This is the "Big Gulp" - one single read for the whole array
    if (ReadProcessMemory(HPROCESS, (LPCVOID)POOL_BASE, pool, pool_size, &bytesRead)) {
        return bytesRead == POOL_SIZE;
    }
    
    return false;
}

__declspec(dllexport) bool parse_character_data(
    CharacterData *character_data
) {
    if (!INIT) return false;
    DWORD exit_code;
    if (!GetExitCodeProcess(HPROCESS, &exit_code) || exit_code != STILL_ACTIVE) return false;
    character_data->allItemsCount = 0;
    if (!fill_flags(character_data->EventFlags, sizeof(character_data->EventFlags))) return false;
    parse_items(&(character_data->commonItemInventoryCount), character_data->commonItemsInventory,
                &(character_data->keyItemInventoryCount), character_data->keyItemsInventory,
                &(character_data->commonItemStorageCount), character_data->commonItemsStorage,
                &(character_data->keyItemStorageCount), character_data->keyItemsStorage);
    if (!read_all_items_record(character_data->allItems, &character_data->allItemsCount)) return false;
    return true;
}

__declspec(dllexport) int get_deltas(
    EventDelta *out_deltas,      // The array Python provided
    uint32_t max_deltas,              // The size of that array (to prevent overflow)
    const unsigned char *current, // The current 1.8MB pool
    const unsigned char *past,    // The previous 1.8MB pool
    size_t pool_size             // 1833375
) {
    int current_deltas = 0;
    for (int i = 0; i < pool_size; i++) {
        if (current_deltas == max_deltas) break;
                if (current[i] != past[i]) {
                    for (int bit = 0; bit < 8; bit++) {
                        int bit_mask = 7 - bit;
                        bool old_bit = (past[i] >> bit_mask) & 1;
                        bool new_bit = (current[i] >> bit_mask) & 1;

                        if (old_bit != new_bit) {
                            uint32_t offset = i * 8 + (7 - bit);
                            uint32_t event_id = fast_reverse_map(offset);
                            out_deltas[current_deltas].event_id = event_id;
                            out_deltas[current_deltas].changed_to = new_bit;
                            current_deltas++;
                        }
                    }
                }
            }
    return current_deltas;
}

__declspec(dllexport) int get_deltas_avx(
    EventDelta *out_deltas,
    uint32_t max_deltas,
    const unsigned char *current,
    const unsigned char *past,
    size_t pool_size
) {
    int current_deltas = 0;
    size_t chunks_32 = pool_size / 32;

    for (size_t c = 0; c < chunks_32; c++) {
        size_t byte_idx = c * 32;

        __m256i curr_vec = _mm256_loadu_si256((const __m256i*)(current + byte_idx));
        __m256i past_vec = _mm256_loadu_si256((const __m256i*)(past + byte_idx));

        __m256i diff = _mm256_xor_si256(curr_vec, past_vec);

        if (!_mm256_testz_si256(diff, diff)) {
            
            __m256i cmp = _mm256_cmpeq_epi8(curr_vec, past_vec);
            uint32_t byte_diff_mask = ~_mm256_movemask_epi8(cmp);

            while (byte_diff_mask != 0) {
                int offset_in_chunk = __builtin_ctz(byte_diff_mask);

                size_t i = byte_idx + offset_in_chunk;
                for (int bit = 0; bit < 8; bit++) {
                    int bit_mask = 7 - bit;
                    bool old_bit = (past[i] >> bit_mask) & 1;
                    bool new_bit = (current[i] >> bit_mask) & 1;

                    if (old_bit != new_bit) {
                        if (current_deltas >= max_deltas) return current_deltas;

                        uint32_t offset = (uint32_t)(i * 8 + (7 - bit));
                        out_deltas[current_deltas].event_id = fast_reverse_map(offset);
                        out_deltas[current_deltas].changed_to = new_bit;
                        current_deltas++;
                    }
                }

                byte_diff_mask &= byte_diff_mask - 1;
            }
        }
    }

    for (size_t i = chunks_32 * 32; i < pool_size; i++) {
        if (current[i] != past[i]) {
            for (int bit = 0; bit < 8; bit++) {
                int bit_mask = 7 - bit;
                bool old_bit = (past[i] >> bit_mask) & 1;
                bool new_bit = (current[i] >> bit_mask) & 1;
                if (old_bit != new_bit) {
                    if (current_deltas >= max_deltas) return current_deltas;
                    out_deltas[current_deltas].event_id = fast_reverse_map(i * 8 + (7 - bit));
                    out_deltas[current_deltas].changed_to = new_bit;
                    current_deltas++;
                }
            }
        }
    }

    return current_deltas;
}

BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpvReserved) {
    build_reverse_map();
    return TRUE;
}