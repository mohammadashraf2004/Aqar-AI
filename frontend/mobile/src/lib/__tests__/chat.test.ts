import type { ChatResponse } from "@re/shared";

import { chatRecommendations, chatSearchUnits, voiceToolCards } from "../chat";

describe("chatSearchUnits", () => {
  it("maps backend search units to card data, deriving piastres from EGP", () => {
    const res = {
      property_result: {
        search: {
          units: [
            {
              unit_id: 1,
              unit_number: "A-501",
              project_name: "Zed East",
              city: "New Cairo",
              bedrooms: 3,
              size_m2: 140,
              price_egp: 8_200_000,
              status: "available",
              has_3d: true,
              availability: "Available now",
            },
          ],
        },
      },
    } as unknown as ChatResponse;

    const [card] = chatSearchUnits(res);
    expect(card).toMatchObject({
      unitId: 1,
      unitNumber: "A-501",
      projectName: "Zed East",
      pricePiastres: 820_000_000,
      bedrooms: 3,
      has3d: true,
      availabilityLabel: "Available now",
    });
  });

  it("returns an empty list when there is no search payload", () => {
    expect(chatSearchUnits({} as ChatResponse)).toEqual([]);
  });
});

describe("chatRecommendations", () => {
  it("carries score + reasons through", () => {
    const res = {
      property_result: {
        recommendation: {
          recommendations: [
            { unit_id: 9, unit_number: "V-2", price_egp: 15_000_000, score: 0.83, reasons: ["Budget fit"] },
          ],
        },
      },
    } as unknown as ChatResponse;

    const [card] = chatRecommendations(res);
    expect(card).toMatchObject({ unitId: 9, pricePiastres: 1_500_000_000, score: 0.83, reasons: ["Budget fit"] });
  });
});

describe("voiceToolCards", () => {
  it("handles a search_units tool result", () => {
    const cards = voiceToolCards("search_units", {
      units: [{ unit_id: 2, unit_number: "B-1", price_piastres: 500_000_000, status: "reserved" }],
    });
    expect(cards).toHaveLength(1);
    expect(cards[0]).toMatchObject({ unitId: 2, pricePiastres: 500_000_000, status: "reserved" });
  });

  it("handles a recommend_units tool result", () => {
    const cards = voiceToolCards("recommend_units", {
      recommendations: [{ unit_id: 3, unit_number: "C-9", price_egp: 9_000_000, score: 0.7 }],
    });
    expect(cards[0]).toMatchObject({ unitId: 3, pricePiastres: 900_000_000, score: 0.7 });
  });

  it("returns [] for an unrelated tool", () => {
    expect(voiceToolCards("calculate_payment_plan", { total: 1 })).toEqual([]);
  });
});
