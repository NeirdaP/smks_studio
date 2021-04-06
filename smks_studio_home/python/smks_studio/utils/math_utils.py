# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

EPSILON = 0.001


def transform_is_identity(similar_transforms, epsilon=EPSILON):
    for i in range(2):
        for j in range(3):
            if abs(similar_transforms[i][j]) > epsilon:
                return False
    for j in range(3):
        if abs(similar_transforms[2][j]-1) > epsilon:
            return False
    return True
