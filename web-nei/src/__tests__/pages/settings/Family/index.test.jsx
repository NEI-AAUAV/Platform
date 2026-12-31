import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

const member = (id, name, extra = {}) => ({
  id, name, sex: "F", start_year: 20, patrao_id: null, user_roles: [], ...extra,
});
const ana = member(1, "Ana");
const rui = member(2, "Rui");
// Beyond the 500 members the page keeps in memory
const zita = member(900, "Zita");

vi.mock("../../../../services/FamilyService", () => ({
  default: {
    getUsers: vi.fn(),
    getUserById: vi.fn(),
    getUserChildren: vi.fn(),
    getYears: vi.fn(),
    getCourses: vi.fn(),
    getRoleTree: vi.fn(),
    getRolesForUser: vi.fn(),
    updateUser: vi.fn(),
    deleteUser: vi.fn(),
  },
}));
vi.mock("../../../../stores/useUserStore", () => ({
  useUserStore: (selector) => selector({ scopes: ["manager-family"], sessionLoading: false }),
}));

import FamilyService from "../../../../services/FamilyService";
import { Component as FamilyAdmin } from "../../../../pages/settings/Family";

const renderPage = async () => {
  render(<MemoryRouter><FamilyAdmin /></MemoryRouter>);
  await screen.findByText("Rui");
};

const filterByInsignia = async () => {
  fireEvent.click(screen.getByText("Filtrar por Insígnia"));
  fireEvent.click(await screen.findByText("NEI"));
  fireEvent.click(await screen.findByText(/^Selecionar NEI/));
  await waitFor(() => expect(screen.queryByText("Rui")).not.toBeInTheDocument());
};

const selectAll = async () => {
  fireEvent.click(within(screen.getByRole("table")).getAllByRole("checkbox")[1]);
  fireEvent.click(await screen.findByText(/Selecionar todos/));
};

describe("Family admin", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    FamilyService.getUsers.mockImplementation(async ({ role_id, skip = 0, limit = 100 }) => {
      if (!role_id) return { items: [ana, rui], total: 2 };
      const matches = [ana, zita];
      // The list shows one page of 20; pretend only Ana fits on it
      return { items: limit === 20 ? [ana] : matches.slice(skip, skip + limit), total: 2 };
    });
    FamilyService.getUserChildren.mockResolvedValue([]);
    FamilyService.getYears.mockResolvedValue([20]);
    FamilyService.getCourses.mockResolvedValue({ items: [] });
    FamilyService.getRoleTree.mockResolvedValue([{ id: ".1.", name: "NEI", children: [] }]);
    FamilyService.getRolesForUser.mockResolvedValue({ items: [] });
    FamilyService.updateUser.mockResolvedValue({});
    FamilyService.deleteUser.mockResolvedValue({});
  });

  it("selects everyone the filters match, and nobody else", async () => {
    await renderPage();
    await filterByInsignia();
    await selectAll();
    expect(await screen.findByText("2 selecionados")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Eliminar"));
    fireEvent.change(await screen.findByPlaceholderText("ELIMINAR"), { target: { value: "ELIMINAR" } });
    fireEvent.click(screen.getByText(/Eliminar 2 membro/));

    await waitFor(() => expect(FamilyService.deleteUser).toHaveBeenCalledTimes(2));
    expect(FamilyService.deleteUser.mock.calls.map(([id]) => id).sort((a, b) => a - b)).toEqual([1, 900]);
  });

  it("keeps the selection when the full list cannot be loaded", async () => {
    await renderPage();
    await filterByInsignia();
    FamilyService.getUsers.mockRejectedValue(new Error("down"));
    await selectAll();

    expect(await screen.findByText("Erro ao selecionar membros")).toBeInTheDocument();
    expect(screen.getByText("1 selecionado")).toBeInTheDocument();
  });

  it("makes the pedaços roots before deleting their patrão", async () => {
    FamilyService.getUserChildren.mockResolvedValue([member(7, "Pedaço", { patrao_id: 2, end_year: 23 })]);
    await renderPage();

    fireEvent.click(within(screen.getByText("Rui").closest("tr")).getByTitle("Eliminar"));
    await screen.findByText("Membro com Pedaços");
    fireEvent.click(screen.getAllByText("Eliminar").at(-1));

    await waitFor(() => expect(FamilyService.deleteUser).toHaveBeenCalledWith(2));
    expect(FamilyService.updateUser).toHaveBeenCalledExactlyOnceWith(7, { patrao_id: null });
    expect(FamilyService.updateUser.mock.invocationCallOrder[0])
      .toBeLessThan(FamilyService.deleteUser.mock.invocationCallOrder[0]);
  });

  it("does not delete the patrão when a pedaço could not be changed", async () => {
    FamilyService.getUserChildren.mockResolvedValue([member(7, "Pedaço", { patrao_id: 2 })]);
    FamilyService.updateUser.mockRejectedValue(new Error("down"));
    await renderPage();

    fireEvent.click(within(screen.getByText("Rui").closest("tr")).getByTitle("Eliminar"));
    await screen.findByText("Membro com Pedaços");
    fireEvent.click(screen.getAllByText("Eliminar").at(-1));

    expect(await screen.findByText("Erro ao eliminar membro")).toBeInTheDocument();
    expect(FamilyService.deleteUser).not.toHaveBeenCalled();
  });
});
