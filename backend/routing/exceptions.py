class RouteTooShortError(Exception):
    def __init__(
        self,
        shortest_distance_miles: float,
        minimum_distance_miles: float = 10,
    ):
        self.shortest_distance_miles = shortest_distance_miles
        self.minimum_distance_miles = minimum_distance_miles

        super().__init__(
            "The available routes are too short for weather analysis. "
            f"The minimum supported route distance is "
            f"{minimum_distance_miles} miles."
        )