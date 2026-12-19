#include "GameDependencies.h"

#include "CDClientManager.h"
#include "CDComponentsRegistryTable.h"
#include "CDObjectsTable.h"
#include "CDObjectSkillsTable.h"
#include "CDSkillBehaviorTable.h"
#include "CDBehaviorTemplateTable.h"
#include "BehaviorTemplate.h"
#include "Entity.h"
#include "InventoryComponent.h"
#include "Item.h"
#include "CDItemComponentTable.h"
#include "eItemType.h"
#include "eLootSourceType.h"
#include "eReplicaComponentType.h"

#include <gtest/gtest.h>

class InventoryGroupTests : public GameDependenciesTest {
protected:
	std::unique_ptr<Entity> entity;
	InventoryComponent* inventory{};

	void SetUp() override {
		SetUpDependencies();
		CDClientManager::GetEntriesMutable<CDComponentsRegistryTable>().insert_or_assign(static_cast<uint64_t>(info.lot), 0);
		entity = std::make_unique<Entity>(1, info);
		inventory = entity->AddComponent<InventoryComponent>(-1);
	}

	void TearDown() override {
		entity.reset();
		TearDownDependencies();
	}

	void Update(const InventoryComponent::GroupUpdateCommand command, const std::string& id, const eInventoryType type, const LOT lot = LOT_NULL) {
		InventoryComponent::GroupUpdate update{};
		update.groupId = id;
		update.groupName = "name";
		update.lot = lot;
		update.inventory = type;
		update.command = command;
		inventory->UpdateGroup(update);
	}

	void AddItemLot(LOT lot, uint32_t stackSize, eItemType itemType = eItemType::CONSUMABLE, const std::string& displayName = "") {
		const auto itemComponentKey = static_cast<uint64_t>(eReplicaComponentType::ITEM) << 32 | lot;
		CDClientManager::GetEntriesMutable<CDComponentsRegistryTable>().insert_or_assign(lot, 0);
		CDClientManager::GetEntriesMutable<CDComponentsRegistryTable>().insert_or_assign(itemComponentKey, lot);

		CDItemComponent item{};
		item.id = lot;
		item.itemType = static_cast<uint32_t>(itemType);
		item.stackSize = stackSize;
		CDClientManager::GetEntriesMutable<CDItemComponentTable>().insert_or_assign(lot, item);

		CDObjects object{};
		object.id = static_cast<uint32_t>(lot);
		object.name = displayName;
		object.displayName = displayName;
		CDClientManager::GetEntriesMutable<CDObjectsTable>().insert_or_assign(object.id, object);
	}

	void AddItemBehavior(LOT lot, uint32_t skillID, uint32_t behaviorID, BehaviorTemplate behaviorType) {
		CDClientManager::GetEntriesMutable<CDObjectSkillsTable>().push_back({static_cast<uint32_t>(lot), skillID, 3, 0});

		CDSkillBehavior skill{};
		skill.skillID = skillID;
		skill.behaviorID = behaviorID;
		CDClientManager::GetEntriesMutable<CDSkillBehaviorTable>().insert_or_assign(skillID, skill);

		CDBehaviorTemplate behavior{};
		behavior.behaviorID = behaviorID;
		behavior.templateID = static_cast<uint32_t>(behaviorType);
		CDClientManager::GetEntriesMutable<CDBehaviorTemplateTable>().insert_or_assign(behaviorID, behavior);
	}
};

TEST_F(InventoryGroupTests, SortItemsByCategoryUsesSequentialSlotsInRequestedOrder) {
	AddItemLot(2000, 1, eItemType::CONSUMABLE, "zeta heal");
	AddItemLot(2001, 1, eItemType::CONSUMABLE, "Armor restoration");
	AddItemLot(2002, 1, eItemType::CONSUMABLE, "Imagination refill");
	AddItemLot(2003, 1, eItemType::CONSUMABLE, "Misc item");
	AddItemLot(2004, 1, eItemType::HAT, "Hat gear");
	AddItemLot(2005, 1, eItemType::RIGHT_HAND, "Axe weapon");
	AddItemLot(2006, 1, eItemType::CONSUMABLE, "Alpha heal");
	AddItemBehavior(2000, 3000, 4000, BehaviorTemplate::HEAL);
	AddItemBehavior(2001, 3001, 4001, BehaviorTemplate::REPAIR_ARMOR);
	AddItemBehavior(2002, 3002, 4002, BehaviorTemplate::IMAGINATION);
	AddItemBehavior(2006, 3006, 4006, BehaviorTemplate::HEAL);
	AddItemBehavior(2006, 3007, 4007, BehaviorTemplate::REPAIR_ARMOR);
	AddItemBehavior(2006, 3008, 4008, BehaviorTemplate::IMAGINATION);

	inventory->AddItem(2005, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(2004, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(2003, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(2002, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(2001, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(2000, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(2006, 1, eLootSourceType::NONE, eInventoryType::ITEMS);

	auto* items = inventory->GetInventory(eInventoryType::ITEMS);
	EXPECT_EQ(items->SortItemsByCategory(), 6u);

	const auto slots = items->GetSlots();
	ASSERT_EQ(slots.size(), 7u);
	EXPECT_EQ(slots.at(0)->GetLot(), 2006);
	EXPECT_EQ(slots.at(1)->GetLot(), 2000);
	EXPECT_EQ(slots.at(2)->GetLot(), 2001);
	EXPECT_EQ(slots.at(3)->GetLot(), 2002);
	EXPECT_EQ(slots.at(4)->GetLot(), 2003);
	EXPECT_EQ(slots.at(5)->GetLot(), 2004);
	EXPECT_EQ(slots.at(6)->GetLot(), 2005);
}

TEST_F(InventoryGroupTests, SortItemsByCategoryPlacesInventorySorterFirst) {
	AddItemLot(18000, 1, eItemType::CONSUMABLE, "Inventory Sorter");
	AddItemLot(2000, 1, eItemType::CONSUMABLE, "Healing item");
	AddItemBehavior(2000, 3000, 4000, BehaviorTemplate::HEAL);

	inventory->AddItem(2000, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(18000, 1, eLootSourceType::NONE, eInventoryType::ITEMS);

	auto* items = inventory->GetInventory(eInventoryType::ITEMS);
	items->SortItemsByCategory();

	const auto slots = items->GetSlots();
	ASSERT_EQ(slots.size(), 2u);
	EXPECT_EQ(slots.at(0)->GetLot(), 18000);
	EXPECT_EQ(slots.at(1)->GetLot(), 2000);
}

TEST_F(InventoryGroupTests, SortItemsByCategoryPreservesStacksWithoutSplittingOrMerging) {
	AddItemLot(18000, 10);
	AddItemLot(2617, 1);
	AddItemBehavior(18000, 3000, 4000, BehaviorTemplate::HEAL);

	inventory->AddItem(2617, 1, eLootSourceType::NONE, eInventoryType::ITEMS);
	inventory->AddItem(18000, 15, eLootSourceType::NONE, eInventoryType::ITEMS);

	auto* items = inventory->GetInventory(eInventoryType::ITEMS);
	items->SortItemsByCategory();

	uint32_t total = 0;
	for (const auto& [slot, item] : items->GetSlots()) {
		if (item->GetLot() == 18000) {
			total += item->GetCount();
			EXPECT_TRUE(slot == 0 || slot == 1);
		}
	}

	EXPECT_EQ(total, 15u);
	EXPECT_EQ(items->GetSlots().at(0)->GetCount(), 10u);
	EXPECT_EQ(items->GetSlots().at(1)->GetCount(), 5u);
	EXPECT_EQ(items->GetSlots().at(2)->GetLot(), 2617);
}

// The client's LWOInventoryComponent_Common::msgUpdateInventoryGroup (0x00c955b0) and msgUpdateInventoryGroupContents
// (0x00ce1f50) map the model vault to the models inventory (m_VaultToPlayerInventory)
TEST_F(InventoryGroupTests, TheModelVaultUsesTheModelsGroups) {
	Update(InventoryComponent::GroupUpdateCommand::ADD, "user_group1", eInventoryType::VAULT_MODELS);
	Update(InventoryComponent::GroupUpdateCommand::ADD_LOT, "user_group1", eInventoryType::VAULT_MODELS, 3001);

	const auto& groups = inventory->GetGroups();
	ASSERT_EQ(groups.at(eInventoryType::MODELS).size(), 1u);
	EXPECT_EQ(groups.at(eInventoryType::MODELS)[0].lots.size(), 1u);
	EXPECT_FALSE(groups.contains(eInventoryType::VAULT_MODELS));
}

TEST_F(InventoryGroupTests, OnlyBricksAndModelsHaveGroups) {
	Update(InventoryComponent::GroupUpdateCommand::ADD, "user_group1", eInventoryType::ITEMS);
	EXPECT_FALSE(inventory->GetGroups().contains(eInventoryType::ITEMS));

	Update(InventoryComponent::GroupUpdateCommand::ADD, "user_group1", eInventoryType::BRICKS);
	EXPECT_EQ(inventory->GetGroups().at(eInventoryType::BRICKS).size(), 1u);
}
