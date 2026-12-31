from left_the_group.habits import habits
from left_the_group.models import Chat


def look(titles, chosen):
    chats = [Chat(id=i, title=t) for i, t in enumerate(titles)]
    return habits(chats, chosen, set(range(len(titles))) - set(chosen))


MOVIES = ["Movies A", "Movies B", "New movies", "𝐌𝐨𝐯𝐢𝐞𝐬 Hub", "Chess"]


def test_three_the_same_way_is_a_habit():
    (h,) = look(MOVIES, {0: "leave", 1: "leave", 2: "leave"})
    assert (h.word, h.decision, h.seen, h.ids) == ("movies", "leave", 3, (3,))


def test_two_is_not_enough():
    assert not look(MOVIES, {0: "leave", 1: "leave"})


def test_a_word_used_both_ways_is_not_a_habit():
    assert not look(MOVIES, {0: "leave", 1: "leave", 2: "stay"})
    assert not look([*MOVIES, "Movies D"], {0: "leave", 1: "leave", 2: "leave", 5: "stay"})


def test_common_words_do_not_count():
    titles = ["Group one", "Group two", "Group six", "Group ten"]
    assert not look(titles, dict.fromkeys(range(3), "leave"))


def test_the_same_chats_are_offered_once():
    titles = ["Lagos Movies"] * 3 + ["Movies in Lagos"]
    assert len(look(titles, dict.fromkeys(range(3), "stay"))) == 1
