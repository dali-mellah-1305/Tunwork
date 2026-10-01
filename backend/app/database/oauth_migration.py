"""Migration additive et idempotente, exécutée au démarrage (aucun compte supprimé)."""


def ensure_oauth_indexes(db):
    # Les identités sont embarquées dans users : création/liaison atomique et
    # aucun compte orphelin entre deux collections, même sans replica set.
    db.users.create_index("oauth_accounts.identity", unique=True, sparse=True,
                          name="unique_oauth_identity")
    db.oauth_flows.create_index("expires_at", expireAfterSeconds=0)
    db.email_challenges.create_index("expires_at", expireAfterSeconds=0)
    db.email_challenges.create_index([("purpose", 1), ("email", 1), ("created_at", -1)])
