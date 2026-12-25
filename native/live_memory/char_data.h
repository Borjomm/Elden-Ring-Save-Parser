#include <stdint.h>

#pragma pack(1)
typedef struct {
    char checksum[16];
    int32_t version;
} CharHeader;

#pragma pack(1)
typedef struct { // 5120 of those, I chose to store as static 12byte structures to avoid dynamic size shenanigans that happen in the savefile //F000h bytes in total
    uint32_t gaHandle;
    uint32_t id;
    uint32_t aowId;
} GaItemEntry;

#pragma pack(1)
typedef struct { // A0h bytes
    uint32_t health; // 4h
    uint32_t maxHealth; // 8h
    uint32_t baseMaxHealth; // Ch
    uint32_t FP; // 10
    uint32_t maxFP; // 14
    uint32_t baseMaxFP; // 18
    uint32_t SP; // 1C
    uint32_t maxSP; // 20
    uint32_t baseMaxSP; // 24
    uint32_t vigor; // 28
    uint32_t mind; // 2C
    uint32_t endurance; // 30
    uint32_t strength; // 34
    uint32_t dexterity; // 38
    uint32_t intelligence; // 3C
    uint32_t faith; // 40
    uint32_t arcane; // 44
    uint32_t humanity; // 48
    uint32_t level; // 4C
    uint32_t souls; // 50
    uint32_t soulMemory; // 54
    uint32_t characterType; // 58
    wchar_t characterName[16]; // 78
    unsigned char gender; // 79
    unsigned char archeType; // 7A
    unsigned char voiceType; // 7B
    unsigned char gift; // 7C
    unsigned char additionalTalismanSlotsCount; // 7D
    unsigned char summonSpiritLevel; // 7E
    unsigned char furlCallingFingerOn; // 7F
    unsigned char matchmakingWeaponLevel; // 80
    unsigned char greatRuneOn; // 81
    unsigned char maxCrimsonFlaskCount; // 82
    unsigned char maxCeruleanFlaskCount; //83
    unsigned char padding[29];
} Player;

#pragma pack(1)
typedef struct { // 48h bytes
    uint32_t leftHand1;
    uint32_t rightHand1;
    uint32_t leftHand2;
    uint32_t rightHand2;
    uint32_t leftHand3;
    uint32_t rightHand3;
    uint32_t arrows1;
    uint32_t bolts1;
    uint32_t arrows2;
    uint32_t bolts2;
    uint32_t head;
    uint32_t chest;
    uint32_t arms;
    uint32_t legs;
    uint32_t talisman1;
    uint32_t talisman2;
    uint32_t talisman3;
    uint32_t talisman4;
} EquippedItemsGaHandles;

#pragma pack(1)
typedef struct { 
    uint32_t gaHandle;
    uint32_t quantity;
} InventoryHeld;

#pragma pack(1)
typedef struct {
    wchar_t characterName[16];
    uint32_t level;
} CharacterSelection;

#pragma pack(1)
typedef struct CharacterData {
    CharacterSelection characterSelection[10]; // 168h
    CharHeader header; // 14h, 0x168 offset
    uint32_t gaItemCount; //4h, 0x17C
    GaItemEntry gaItemEntry[5120]; // F000h, 0x180 offset
    Player player; // A0h, F180 offset
    EquippedItemsGaHandles equippedItems; // 48h, 0xF220 offset
    uint32_t commonItemInventoryCount; // 4h, 0xF268 offset
    InventoryHeld commonItemsInventory[2688]; // 5400h, 0xF26C offset
    uint32_t keyItemInventoryCount; //4h, 0x1466C offset
    InventoryHeld keyItemsInventory[384]; // C00h, 0x14670 offset
    uint32_t commonItemStorageCount; //4h, 0x15270 offset
    InventoryHeld commonItemsStorage[1920]; // 3C00h, 0x15274 offset
    uint32_t keyItemStorageCount; //4h, 0x18E74 offset
    InventoryHeld keyItemsStorage[128]; // 400h, 0x18E78 offset
    uint32_t allItemsCount; //4h, 0x19278 offset
    uint32_t allItems[7000]; //6D60h, 0x1927C offset
    uint32_t totalDeathsCount; //4h, 0x1FFDC offset
    unsigned char EventFlags[1833375]; //1BF99Fh, 0x1FFE0 offset
    unsigned short dlc; //0x2, 0x1df97f offset
} CharacterData;

typedef struct {
    uint32_t item_id;
    uint32_t metadata; // The ghost '1' lives here!
} LiveItemRecordEntry;