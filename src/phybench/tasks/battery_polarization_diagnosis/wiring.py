"""Metre-scale cable routes on the table, with short supported terminal drops."""
from phybench.labkit.electrical import rounded_route, sample_path

TABLE_Z = .04
WIRE_RADIUS = .002
REST_Z = TABLE_Z + WIRE_RADIUS
FIXTURE_TOP = .09
CELL_CENTER = (-.27, -.25, .118)
SPARE_CELL_CENTER = (.36, -.31, .098)
TERMINALS = {
    'positive_fixture': (-.185, -.25, .130),
    'negative_fixture': (-.355, -.25, .130),
    'positive_load': (.05, -.16, .212),
    'negative_load': (.21, -.16, .212),
}
ROUTES = {
    'Positive': (TERMINALS['positive_fixture'], (-.185, -.36, .13),
                 (-.185, -.385, REST_Z), (-.17, -.40, REST_Z),
                 (-.07, -.41, REST_Z), (-.015, -.35, REST_Z),
                 (0., -.25, REST_Z), (0., -.16, REST_Z),
                 (0., -.16, .215), (.05, -.16, .215), TERMINALS['positive_load']),
    'Negative': (TERMINALS['negative_fixture'], (-.355, -.36, .13),
                 (-.355, -.43, REST_Z), (-.20, -.49, REST_Z),
                 (0., -.49, REST_Z), (.27, -.44, REST_Z),
                 (.27, -.16, REST_Z), (.27, -.16, .215),
                 (.21, -.16, .215), TERMINALS['negative_load']),
}


def wire_paths():
    return {name: sample_path(rounded_route(points, bend=.009), step=.001)
            for name, points in ROUTES.items()}
