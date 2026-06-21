"""Built-in baseline slur blacklist for the automod word filter.

Not exhaustive — covers commonly-recognized slurs across major categories
so servers get a sane default without configuring anything. Server admins
can extend it with `/automod word add` or disable it via `/automod defaultlist`.
"""

DEFAULT_BLACKLIST = [
    "nigger",
    "nigga",
    "chink",
    "spic",
    "kike",
    "gook",
    "wetback",
    "beaner",
    "coon",
    "faggot",
    "fag",
    "dyke",
    "tranny",
    "retard",
    "retarded",
    "cripple",
    "paki",
    "raghead",
    "towelhead",
]
