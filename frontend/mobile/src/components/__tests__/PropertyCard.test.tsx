import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react-native";
import type { ReactElement } from "react";

import { PropertyCard, type CardData } from "../property";

// RNTL 14 made `render` async — without the await, `screen` is still the unrendered
// placeholder and every query throws "`render` function has not been called".
const renderWithClient = (ui: ReactElement) =>
  render(<QueryClientProvider client={new QueryClient()}>{ui}</QueryClientProvider>);

const base: CardData = {
  unitId: 1,
  unitNumber: "A-501",
  projectName: "Zed East",
  city: "New Cairo",
  pricePiastres: 820_000_000,
  bedrooms: 3,
  areaM2: 140,
  status: "available",
  has3d: true,
  score: 0.83,
  reasons: ["Budget fit", "Right location", "Delivers 2026", "Extra reason"],
};

describe("PropertyCard", () => {
  it("shows the backend price, a 3D badge and the match score", async () => {
    await renderWithClient(<PropertyCard data={base} />);
    expect(screen.getByText("8,200,000 EGP")).toBeTruthy();
    expect(screen.getByText("3D")).toBeTruthy();
    expect(screen.getByText("83% Match")).toBeTruthy();
  });

  it("caps the reasons list at three", async () => {
    // reasons render as an icon + bare label (no "✓" text prefix)
    await renderWithClient(<PropertyCard data={base} />);
    expect(screen.getByText("Budget fit")).toBeTruthy();
    expect(screen.getByText("Delivers 2026")).toBeTruthy();
    expect(screen.queryByText("Extra reason")).toBeNull();
  });

  it("hides the match score when there is none", async () => {
    await renderWithClient(<PropertyCard data={{ ...base, score: undefined }} />);
    expect(screen.queryByText(/Match$/)).toBeNull();
  });

  it("omits the 3D badge when the unit has no model", async () => {
    await renderWithClient(<PropertyCard data={{ ...base, has3d: false }} />);
    expect(screen.queryByText("3D")).toBeNull();
  });
});
