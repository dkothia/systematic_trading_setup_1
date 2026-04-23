"""
Quick test to verify rebalancing logic works correctly.
"""

# Test case 1: Entry from CASH with 40% target allocation
print("=" * 60)
print("TEST CASE: Entry from CASH with 40% target allocation")
print("=" * 60)

portfolio_value = 10000.0  # $10,000 total
cash = 10000.0
shares = 0.0
price = 50.0
net_pct = 0.40  # target 40% allocation
slippage = 0.001

print(f"\nInitial State:")
print(f"  Portfolio Value: ${portfolio_value:,.2f}")
print(f"  Cash: ${cash:,.2f}")
print(f"  Shares: {shares}")
print(f"  Price: ${price:.2f}")
print(f"  Target Allocation: {net_pct:.1%}")

# Calculate rebalancing
target_value = portfolio_value * net_pct
current_value = shares * price
difference = target_value - current_value

print(f"\nCalculations:")
print(f"  Target Value: ${target_value:,.2f} ({net_pct:.1%} of ${portfolio_value:,.2f})")
print(f"  Current Value: ${current_value:,.2f}")
print(f"  Difference: ${difference:,.2f}")

# Execute trade
buy_price = price * (1 + slippage)
shares_to_buy = difference / buy_price
cost = shares_to_buy * buy_price

cash_after = cash - cost
shares_after = shares + shares_to_buy

print(f"\nExecution:")
print(f"  Buy Price (with slippage): ${buy_price:.2f}")
print(f"  Shares to Buy: {shares_to_buy:.2f}")
print(f"  Cost: ${cost:,.2f}")

print(f"\nFinal State:")
print(f"  Cash: ${cash_after:,.2f}")
print(f"  Shares: {shares_after:.2f}")
print(f"  Position Value: ${shares_after * price:,.2f}")
print(f"  Total Portfolio: ${cash_after + (shares_after * price):,.2f}")
print(f"  Actual Allocation: {(shares_after * price) / (cash_after + (shares_after * price)):.1%}")

# Verify
expected_position_pct = net_pct
actual_position_pct = (shares_after * price) / (cash_after + (shares_after * price))
print(f"\n✓ Target: {expected_position_pct:.1%}, Actual: {actual_position_pct:.1%}")
if abs(expected_position_pct - actual_position_pct) < 0.01:
    print("✅ PASS: Allocation matches target!")
else:
    print("❌ FAIL: Allocation mismatch!")

print("\n" + "=" * 60)
print("TEST COMPLETE")
print("=" * 60)
