/**
 * Grouping and aggregation helpers for the "Insígnias" panel.
 *
 * The API returns one entry per (role, year). Two levels of structure are
 * derived here, both as pure functions returning new objects:
 *
 *  1. groupInsignias - groups by organization AND the body inside it
 *     (ex: "AETTUA › Mesa da Assembleia" vs "AETTUA › Direção"), so roles of
 *     different bodies never share a heading.
 *  2. aggregateBadges - collapses repeated mandates of the same role into a
 *     single entry carrying every year it was held.
 */

const OTHER_ORG = "Outros";

/**
 * Display order of organizations. Faina-related insignias come first, the
 * student unions last. Anything unlisted is sorted alphabetically after these.
 */
export const ORG_PRIORITY = [
    "CF",
    "CS",
    "escrivao",
    "pescador",
    "salgado",
    "Salgadíssima Trindade",
    "Conselho de Cagaréus",
    "Faina Académica",
    "NEI",
    "AETTUA",
    "AAUAv",
];

const orgRank = (org) => {
    const index = ORG_PRIORITY.indexOf(org);
    return index === -1 ? Number.POSITIVE_INFINITY : index;
};

const groupKeyOf = (org, body) => `${org}|${body ?? ""}`;

const bodyOf = (insignia, org) => {
    const parent = insignia.parent_org_name;
    return parent && parent !== org ? parent : null;
};

const compareGroups = (a, b) => {
    const rankA = orgRank(a.org);
    const rankB = orgRank(b.org);
    // Both unranked: fall through to the alphabetical comparison below
    // (subtracting two Infinity values would yield NaN).
    if (rankA !== rankB) return rankA < rankB ? -1 : 1;

    const orgDiff = a.org.localeCompare(b.org, "pt");
    if (orgDiff !== 0) return orgDiff;

    return (a.body || "").localeCompare(b.body || "", "pt");
};

/**
 * Group insignias by organization and by the body inside that organization.
 *
 * @param {Array<Object>} insignias - entries with { name, parent_org_name, ... }
 * @returns {Array<{key: string, org: string, body: string|null, label: string, badges: Array<Object>}>}
 */
export function groupInsignias(insignias) {
    if (!insignias?.length) return [];

    const groups = new Map();

    for (const insignia of insignias) {
        const org = insignia.name || OTHER_ORG;
        const body = bodyOf(insignia, org);
        const key = groupKeyOf(org, body);
        const existing = groups.get(key);

        if (existing) {
            groups.set(key, { ...existing, badges: [...existing.badges, insignia] });
        } else {
            groups.set(key, {
                key,
                org,
                body,
                label: body ? `${org} › ${body}` : org,
                badges: [insignia],
            });
        }
    }

    return [...groups.values()].sort(compareGroups);
}

const roleKeyOf = (insignia) =>
    insignia.role_id || insignia.role_name || insignia.role || insignia.name || OTHER_ORG;

const roleNameOf = (insignia) =>
    insignia.role_name || insignia.role || insignia.name || OTHER_ORG;

const yearOf = (insignia) =>
    typeof insignia.year === "number" ? insignia.year : Number.parseInt(insignia.year, 10);

const latestYear = (entry) => (entry.years.length ? entry.years[0] : Number.NEGATIVE_INFINITY);

/**
 * Collapse repeated mandates of the same role into one entry.
 *
 * @param {Array<Object>} badges - insignias of a single group
 * @returns {Array<{roleKey: string, roleName: string, icon: string|null, format: string,
 *                  years: Array<number>, mandates: number, badges: Array<Object>}>}
 */
export function aggregateBadges(badges) {
    if (!badges?.length) return [];

    const byRole = new Map();

    for (const badge of badges) {
        const roleKey = roleKeyOf(badge);
        const existing = byRole.get(roleKey);

        if (existing) {
            byRole.set(roleKey, {
                ...existing,
                icon: existing.icon || badge.icon || null,
                badges: [...existing.badges, badge],
            });
        } else {
            byRole.set(roleKey, {
                roleKey,
                roleName: roleNameOf(badge),
                icon: badge.icon || null,
                format: badge.year_display_format || "civil",
                badges: [badge],
            });
        }
    }

    return [...byRole.values()]
        .map((entry) => {
            const years = entry.badges
                .map(yearOf)
                .filter((year) => Number.isFinite(year))
                .sort((a, b) => b - a);

            return { ...entry, years, mandates: entry.badges.length };
        })
        .sort((a, b) => latestYear(b) - latestYear(a));
}

/**
 * Nest the groups one level further: one entry per organization, each holding
 * its bodies. Keeps bodies apart (roles of different bodies never mix) while
 * naming the organization only once.
 *
 * @param {Array<Object>} insignias - entries with { name, parent_org_name, ... }
 * @returns {Array<{org: string, bodies: Array<{key: string, body: string|null, badges: Array<Object>}>}>}
 */
export function groupInsigniasByOrg(insignias) {
    const groups = groupInsignias(insignias);
    if (!groups.length) return [];

    const byOrg = new Map();

    for (const group of groups) {
        const body = { key: group.key, body: group.body, badges: group.badges };
        const existing = byOrg.get(group.org);

        if (existing) {
            byOrg.set(group.org, { ...existing, bodies: [...existing.bodies, body] });
        } else {
            byOrg.set(group.org, { org: group.org, bodies: [body] });
        }
    }

    // groupInsignias already sorted by priority then body, and Map preserves
    // insertion order, so the organizations come out in that same order.
    return [...byOrg.values()];
}
