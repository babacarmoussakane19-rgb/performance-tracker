"""Pure business rules: no database, no HTTP, no clock.

Every function takes the data and "today" as arguments, which is what makes the
rules testable and reusable by future consumers such as an AI module.
"""
