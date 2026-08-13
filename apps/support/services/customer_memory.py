from collections import Counter


class CustomerMemory:
    """
    Mémoire des préférences d'un client.
    """

    def build_profile(self, session):

        messages = session.messages.all()

        words = []

        for message in messages:

            words.extend(
                message.content.lower().split()
            )

        common = Counter(words).most_common(20)

        return {
            "favorite_words": common,
            "messages": messages.count(),
        }