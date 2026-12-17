class TransactionRuleError(Exception):
    """A business-rule violation on a transaction (e.g. a transfer to the same account).

    The message is safe to show to the user; the API turns it into a 422.
    """


class TransactionNotPlannedError(Exception):
    """Posting a transaction that is not planned (it already counts)."""


class BankHeldError(TransactionRuleError):
    """A change by hand to what a linked account's bank says (`Transaction.bank_facts`): adding,
    removing, or changing the amount, day, account or direction there. A 422, like any rule."""
