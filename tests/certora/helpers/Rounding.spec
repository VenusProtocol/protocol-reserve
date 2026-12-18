/*
 * A quotient stated with products, so no rule has to divide.
 */

/// `q` is `n / d` rounded down
definition isFloor(mathint q, mathint n, mathint d) returns bool = q * d <= n && n < (q + 1) * d;

/// `q` is `n / d` rounded up
definition isCeil(mathint q, mathint n, mathint d) returns bool = q * d >= n && (q - 1) * d < n;

/// 100% with 18 decimals
definition ONE() returns mathint = 10^18;

/// 100% in basis points
definition BPS() returns mathint = 10000;
