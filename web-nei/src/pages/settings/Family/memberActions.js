import FamilyService from "services/FamilyService";

// Largest page the API returns
const PAGE_SIZE = 500;

/**
 * Every member that matches the filters, across all pages.
 * @param {Object} filters - same filters as FamilyService.getUsers
 * @returns {Promise<Array>} Members
 */
export async function fetchAllMembers(filters) {
    // Sorted by id so that members with the same name cannot shift between pages
    const params = { ...filters, sort_by: "id", order: "asc", limit: PAGE_SIZE };
    let members = [];
    for (;;) {
        const { items = [] } = await FamilyService.getUsers({ ...params, skip: members.length });
        members = [...members, ...items];
        if (items.length < PAGE_SIZE) return members;
    }
}

/**
 * Delete a member after giving their pedaços another patrão.
 * The member is kept if any pedaço could not be changed.
 * @param {number} userId - Member to delete
 * @param {Array} children - Their pedaços
 * @param {number|null} newPatraoId - null makes the pedaços roots
 */
export async function deleteMember(userId, children = [], newPatraoId = null) {
    await Promise.all(
        children.map((child) => FamilyService.updateUser(child.id, { patrao_id: newPatraoId }))
    );
    await FamilyService.deleteUser(userId);
}
