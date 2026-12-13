import pandas as pd

def forceatlas2_layout(
    nodes: pd.DataFrame,
    edges: pd.DataFrame,
    *,
    iterations: int = ...,
    seed: int | None = ...,
    **kwargs: object,
) -> pd.DataFrame: ...
