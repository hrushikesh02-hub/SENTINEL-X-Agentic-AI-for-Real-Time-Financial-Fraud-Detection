# Sparkov review notes

These project notes were written on 2027-01-02 for retrospective research. They describe the scope of this simulation. They are not payment records or an external fraud policy.

## Overlap

Two cards can share merchants simply because both shoppers visit popular stores. A shared merchant path shows two purchases. It cannot establish coordination, common ownership or fraud. Each example identifies the two payment records supporting the connection.

## Merchant

Merchant history counts earlier payments, distinct card aliases and the total amount at the selected merchant. Repeat purchases increase the payment count without increasing the number of distinct cards. The selected card's prior payment count measures previous visits within this window.

## Card

Recent card activity lists the latest purchases made with the selected card before the reference payment. The list is capped. It may omit earlier purchases even inside the requested window.

## Timing

The historical window includes its start and excludes the reference receipt time. Simultaneous payments and later transactions are excluded on both sides of a path. The simulation assumes immediate receipt. A delayed feed could have shown less information.

## Coverage

An empty history means no matching payments were observed during the available interval. The snapshot covers only the first quarter of 2019. Missing earlier data can make an existing shopping relationship look new.

## Identity

A card alias is not a verified person. The graph contains no device identifiers, account ownership records or direct transfers between people. It cannot identify a cardholder or confirm shared devices.

## Explanation

TreeSHAP explains how features contributed to an XGBoost model score relative to a baseline. Contributions are on the raw margin scale. They do not establish causation. The frozen classifier did not use these graph connections as features.

## Outcomes

A review flag reflects a limited review budget. It does not establish that a payment was fraudulent. Fraud labels and investigation outcomes are absent from the payment graph. A reviewer needs independent evidence to reach a verdict.
