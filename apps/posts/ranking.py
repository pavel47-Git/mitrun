"""
Algorithme du fil « Pour toi » (cahier des charges 5.4) :

    score = affinité × engagement × fraîcheur × qualité × mise en avant

- affinité : abonnement à l'auteur, j'aime et commentaires passés sur ses
  publications (90 jours) ;
- engagement : j'aime + 3 × commentaires + 4 × partages, en échelle logarithmique ;
- fraîcheur : demi-vie de 18 heures ;
- qualité : média, texte de 80 caractères ou plus, offre pro ;
- mise en avant : offres des pros abonnés au Booster (« Sponsorisé »).

Diversité : jamais deux publications du même auteur à la suite, au plus une
sponsorisée toutes les quatre. Ces fonctions sont pures : elles ne touchent
pas à la base de données et se testent isolément.
"""

import math
from dataclasses import dataclass, field

HALF_LIFE_HOURS = 18
SPONSORED_GAP = 4
LONG_TEXT = 80


@dataclass
class Candidate:
    pk: int
    author_id: int
    age_hours: float
    likes: int = 0
    comments: int = 0
    shares: int = 0
    has_media: bool = False
    text_length: int = 0
    is_offer: bool = False
    sponsored: bool = False
    follows_author: bool = False
    liked_author: int = 0
    commented_author: int = 0
    score: float = field(default=0.0)


def affinity(follows: bool, likes_on_author: int, comments_on_author: int) -> float:
    return 1.0 + (1.5 if follows else 0.0) + 0.15 * min(likes_on_author, 20) + 0.3 * min(comments_on_author, 10)


def engagement(likes: int, comments: int, shares: int) -> float:
    return 1.0 + math.log1p(likes + 3 * comments + 4 * shares)


def freshness(age_hours: float) -> float:
    return 0.5 ** (max(age_hours, 0.0) / HALF_LIFE_HOURS)


def quality(has_media: bool, text_length: int, is_offer: bool) -> float:
    return 1.0 + (0.3 if has_media else 0.0) + (0.2 if text_length >= LONG_TEXT else 0.0) + (0.25 if is_offer else 0.0)


def promotion(sponsored: bool) -> float:
    return 1.6 if sponsored else 1.0


def score(candidate: Candidate) -> float:
    return (
        affinity(candidate.follows_author, candidate.liked_author, candidate.commented_author)
        * engagement(candidate.likes, candidate.comments, candidate.shares)
        * freshness(candidate.age_hours)
        * quality(candidate.has_media, candidate.text_length, candidate.is_offer)
        * promotion(candidate.sponsored)
    )


def diversify(ranked: list[Candidate]) -> list[Candidate]:
    """
    Réordonne la liste classée : jamais deux fois le même auteur à la suite,
    au plus une publication sponsorisée toutes les quatre. Quand seule une
    sponsorisée trop proche reste disponible, elle perd sa mise en avant.
    """
    pending = list(ranked)
    result: list[Candidate] = []
    last_sponsored = -SPONSORED_GAP
    while pending:
        chosen = None
        for index, item in enumerate(pending):
            if result and item.author_id == result[-1].author_id:
                continue
            if item.sponsored and len(result) - last_sponsored < SPONSORED_GAP:
                continue
            chosen = index
            break
        if chosen is None:
            # Plus aucun candidat idéal : on privilégie un autre auteur, puis une non-sponsorisée.
            different = [i for i, item in enumerate(pending) if not result or item.author_id != result[-1].author_id]
            chosen = different[0] if different else 0
            if pending[chosen].sponsored and len(result) - last_sponsored < SPONSORED_GAP:
                pending[chosen].sponsored = False
        item = pending.pop(chosen)
        if item.sponsored:
            last_sponsored = len(result)
        result.append(item)
    return result


def rank(candidates: list[Candidate]) -> list[Candidate]:
    for candidate in candidates:
        candidate.score = score(candidate)
    ordered = sorted(candidates, key=lambda c: (-c.score, -c.pk))
    return diversify(ordered)
