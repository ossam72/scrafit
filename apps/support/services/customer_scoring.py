class CustomerScoringService:
    """
    Score commercial des clients Polyraaga.

    Permet de détecter les prospects
    ayant une forte probabilité d'achat.
    """


    INTENT_POINTS = {

        "ORDER": 40,

        "PRICE": 25,

        "SEARCH_PRODUCT": 20,

        "DELIVERY": 10,

        "HUMAN": 15,

    }


    def calculate(
        self,
        session,
        intents=None
    ):

        score = 0


        messages_count = session.messages.count()


        # Engagement client
        if messages_count >= 5:
            score += 10


        if messages_count >= 15:
            score += 10



        # Analyse intentions

        if intents:

            for intent in intents:

                score += self.INTENT_POINTS.get(
                    intent,
                    0
                )


        # Maximum 100

        score = min(
            score,
            100
        )


        return {

            "score": score,

            "category": self.category(
                score
            )

        }



    def category(
        self,
        score
    ):

        if score >= 80:

            return "HOT_PROSPECT"


        elif score >= 50:

            return "INTERESTED"


        elif score >= 20:

            return "COLD_PROSPECT"


        return "UNKNOWN"