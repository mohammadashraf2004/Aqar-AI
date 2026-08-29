import { describe, expect, it } from "vitest";

import type { UserOut } from "@re/shared";

import { canAdministerDeveloper, developerIdFor } from "../api";

function user(partial: Partial<UserOut>): UserOut {
  return {
    id: 1,
    email: "d@example.com",
    full_name: null,
    phone: null,
    locale: "en",
    role: "developer_admin",
    is_active: true,
    memberships: [],
    ...partial,
  } as UserOut;
}

describe("developerIdFor", () => {
  it("returns the first developer_admin/sales membership for a developer user", () => {
    const u = user({
      role: "developer_admin",
      memberships: [
        { developer_id: 7, role: "developer_admin" },
        { developer_id: 9, role: "developer_sales" },
      ] as UserOut["memberships"],
    });
    expect(developerIdFor(u)).toBe(7);
  });

  it("returns the first membership for a platform_admin", () => {
    const u = user({
      role: "platform_admin",
      memberships: [{ developer_id: 42, role: "developer_sales" }] as UserOut["memberships"],
    });
    expect(developerIdFor(u)).toBe(42);
  });

  it("returns null when the user has no usable membership", () => {
    expect(developerIdFor(user({ role: "developer_admin", memberships: [] }))).toBeNull();
  });
});

describe("canAdministerDeveloper", () => {
  const memberships = [
    { developer_id: 7, role: "developer_admin" },
    { developer_id: 9, role: "developer_sales" },
  ] as UserOut["memberships"];

  it("is true only for the tenant the user actually administers", () => {
    const u = user({ role: "developer_admin", memberships });
    expect(canAdministerDeveloper(u, 7)).toBe(true);
    // Admin somewhere is not admin everywhere: on 9 they are only sales.
    expect(canAdministerDeveloper(u, 9)).toBe(false);
    expect(canAdministerDeveloper(u, 11)).toBe(false);
  });

  it("is false without a resolved tenant", () => {
    expect(canAdministerDeveloper(user({ memberships }), null)).toBe(false);
  });

  it("is true for a platform admin", () => {
    expect(canAdministerDeveloper(user({ role: "platform_admin" }), 7)).toBe(true);
  });
});
