import { describe, expect, it } from "vitest";
import { billingReturn, purchaseHref } from "./billing";
const id = "12345678-1234-1234-1234-123456789abc";
describe("purchase authentication continuation", () => {
  it("sends an anonymous buyer to login with the selected pack", () => {
    expect(purchaseHref(id, false)).toBe("/login?next=" + encodeURIComponent("/payment/checkout?plan=" + id));
    expect(purchaseHref(id, true)).toBe("/payment/checkout?plan=" + id);
  });
  it("retains only the permitted billing route and identifier", () => {
    expect(billingReturn("/payment/checkout?plan=" + id + "&price=1")).toBe("/payment/checkout?plan=" + id);
    expect(billingReturn("/payment/return?transaction=" + id + "&result=success")).toBe("/payment/return?transaction=" + id);
  });
  it.each(["https://evil.test", "//evil.test", "/payment/\\evil.test", "/admin", "/payment/checkout?plan=bad", "/payment/return?transaction=../admin"])("rejects unsafe continuation %s", value => {
    expect(billingReturn(value)).toBeNull();
  });
});
