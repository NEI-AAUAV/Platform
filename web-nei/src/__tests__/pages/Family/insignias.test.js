import { describe, test, expect } from "vitest";

import { groupInsignias, groupInsigniasByOrg, aggregateBadges, ORG_PRIORITY } from "../../../pages/Family/insignias";
import { formatYearRange } from "../../../pages/Family/utils";

const insignia = (overrides) => ({
    name: "AETTUA",
    parent_org_name: null,
    role_id: ".3.32.38.",
    role_name: "Secretário",
    year: 23,
    year_display_format: "academic",
    icon: null,
    ...overrides,
});

describe("groupInsignias", () => {
    test("separates bodies of the same organization", () => {
        // Arrange
        const insignias = [
            insignia({ role_id: ".3.32.38.", role_name: "Secretário", parent_org_name: "Direção" }),
            insignia({ role_id: ".3.33.42.", role_name: "Segundo Secretário", parent_org_name: "Mesa da Assembleia" }),
            insignia({ role_id: ".3.34.46.", role_name: "Secretário", parent_org_name: "Conselho Fiscal" }),
        ];

        // Act
        const groups = groupInsignias(insignias);

        // Assert
        expect(groups).toHaveLength(3);
        expect(groups.map(g => g.body).sort()).toEqual(["Conselho Fiscal", "Direção", "Mesa da Assembleia"]);
        expect(groups.every(g => g.badges.length === 1)).toBe(true);
    });

    test("labels the group as organization then body", () => {
        // Arrange
        const insignias = [insignia({ parent_org_name: "Direção" })];

        // Act
        const [group] = groupInsignias(insignias);

        // Assert
        expect(group.label).toBe("AETTUA › Direção");
    });

    test("omits the body when the organization has none", () => {
        // Arrange
        const insignias = [insignia({ name: "CF", parent_org_name: null, role_name: "Comissão de Faina" })];

        // Act
        const [group] = groupInsignias(insignias);

        // Assert
        expect(group.label).toBe("CF");
        expect(group.body).toBeNull();
    });

    test("ignores a parent equal to the organization", () => {
        // Arrange
        const insignias = [insignia({ name: "NEI", parent_org_name: "NEI" })];

        // Act
        const [group] = groupInsignias(insignias);

        // Assert
        expect(group.label).toBe("NEI");
    });

    test("orders groups by the fixed organization priority", () => {
        // Arrange
        const insignias = [
            insignia({ name: "AAUAv", parent_org_name: null }),
            insignia({ name: "NEI", parent_org_name: null }),
            insignia({ name: "CF", parent_org_name: null }),
            insignia({ name: "AETTUA", parent_org_name: "Direção" }),
            insignia({ name: "CS", parent_org_name: null }),
        ];

        // Act
        const groups = groupInsignias(insignias);

        // Assert
        expect(groups.map(g => g.org)).toEqual(["CF", "CS", "NEI", "AETTUA", "AAUAv"]);
    });

    test("places unknown organizations after the known ones", () => {
        // Arrange
        const insignias = [
            insignia({ name: "Zeta", parent_org_name: null }),
            insignia({ name: "CF", parent_org_name: null }),
            insignia({ name: "Alfa", parent_org_name: null }),
        ];

        // Act
        const groups = groupInsignias(insignias);

        // Assert
        expect(groups.map(g => g.org)).toEqual(["CF", "Alfa", "Zeta"]);
    });

    test("returns empty array when there are no insignias", () => {
        // Arrange / Act / Assert
        expect(groupInsignias([])).toEqual([]);
        expect(groupInsignias(undefined)).toEqual([]);
    });

    test("keeps CF and CS ahead of the student unions in the priority list", () => {
        // Arrange / Act / Assert
        expect(ORG_PRIORITY.indexOf("CF")).toBeLessThan(ORG_PRIORITY.indexOf("NEI"));
        expect(ORG_PRIORITY.indexOf("CS")).toBeLessThan(ORG_PRIORITY.indexOf("AETTUA"));
    });
});

describe("aggregateBadges", () => {
    test("collapses repeated mandates of the same role", () => {
        // Arrange
        const badges = [
            insignia({ role_id: ".3.33.42.", role_name: "Segundo Secretário", year: 22 }),
            insignia({ role_id: ".3.33.42.", role_name: "Segundo Secretário", year: 23 }),
        ];

        // Act
        const [entry] = aggregateBadges(badges);

        // Assert
        expect(entry.mandates).toBe(2);
        expect(entry.years).toEqual([23, 22]);
        expect(entry.roleName).toBe("Segundo Secretário");
    });

    test("keeps distinct roles apart", () => {
        // Arrange
        const badges = [
            insignia({ role_id: ".3.33.42.", role_name: "Segundo Secretário", year: 22 }),
            insignia({ role_id: ".3.33.41.", role_name: "Primeiro Secretário", year: 24 }),
        ];

        // Act
        const entries = aggregateBadges(badges);

        // Assert
        expect(entries).toHaveLength(2);
        expect(entries.map(e => e.roleName)).toEqual(["Primeiro Secretário", "Segundo Secretário"]);
    });

    test("inherits the icon from any mandate that has one", () => {
        // Arrange
        const badges = [
            insignia({ year: 22, icon: null }),
            insignia({ year: 23, icon: "/icon.svg" }),
        ];

        // Act
        const [entry] = aggregateBadges(badges);

        // Assert
        expect(entry.icon).toBe("/icon.svg");
    });

    test("falls back to civil format when none is set", () => {
        // Arrange
        const badges = [insignia({ year_display_format: undefined })];

        // Act
        const [entry] = aggregateBadges(badges);

        // Assert
        expect(entry.format).toBe("civil");
    });
});

describe("formatYearRange", () => {
    test("formats a single year", () => {
        // Arrange / Act / Assert
        expect(formatYearRange([22], "academic")).toBe("22/23");
    });

    test("formats contiguous years as a range", () => {
        // Arrange / Act / Assert
        expect(formatYearRange([24, 23, 22], "academic")).toBe("22/23 – 24/25");
        expect(formatYearRange([22, 23], "civil")).toBe("2022 – 2023");
    });

    test("lists non-contiguous years newest first", () => {
        // Arrange / Act / Assert
        expect(formatYearRange([25, 22], "civil")).toBe("2025, 2022");
    });

    test("elides long non-contiguous lists", () => {
        // Arrange / Act / Assert
        expect(formatYearRange([18, 20, 22, 25], "civil")).toBe("2025, 2022, 2020, …");
    });

    test("returns a dash without years", () => {
        // Arrange / Act / Assert
        expect(formatYearRange([], "civil")).toBe("-");
    });
});

describe("groupInsigniasByOrg", () => {
    test("nests the bodies under a single organization entry", () => {
        // Arrange
        const insignias = [
            insignia({ parent_org_name: "Direção", role_name: "Secretário" }),
            insignia({ parent_org_name: "Mesa da Assembleia", role_name: "Segundo Secretário" }),
            insignia({ parent_org_name: "Conselho Fiscal", role_name: "Relator" }),
        ];

        // Act
        const orgs = groupInsigniasByOrg(insignias);

        // Assert
        expect(orgs).toHaveLength(1);
        expect(orgs[0].org).toBe("AETTUA");
        expect(orgs[0].bodies.map(b => b.body)).toEqual([
            "Conselho Fiscal",
            "Direção",
            "Mesa da Assembleia",
        ]);
    });

    test("keeps the organization priority order", () => {
        // Arrange
        const insignias = [
            insignia({ name: "AETTUA", parent_org_name: "Direção" }),
            insignia({ name: "CF", parent_org_name: null }),
            insignia({ name: "NEI", parent_org_name: null }),
        ];

        // Act
        const orgs = groupInsigniasByOrg(insignias);

        // Assert
        expect(orgs.map(o => o.org)).toEqual(["CF", "NEI", "AETTUA"]);
    });

    test("gives an organization without bodies a single null body", () => {
        // Arrange
        const insignias = [insignia({ name: "NEI", parent_org_name: null })];

        // Act
        const [org] = groupInsigniasByOrg(insignias);

        // Assert
        expect(org.bodies).toHaveLength(1);
        expect(org.bodies[0].body).toBeNull();
    });

    test("returns empty array without insignias", () => {
        // Arrange / Act / Assert
        expect(groupInsigniasByOrg([])).toEqual([]);
    });
});
