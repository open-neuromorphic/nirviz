from dataclasses import dataclass
import yaml
import re
import graphviz
import nir
import typing
import importlib.util
import importlib.resources
import pathlib
import PIL
import PIL.Image
import io


@dataclass
class visualize:
    nir_graph: typing.Union['nir.NIRGraph', str, pathlib.Path]
    style_file: typing.Optional[pathlib.Path] = None
    orientation: typing.Optional[str] = None
    DEFAULT_STYLE_FILE = importlib.resources.files(__package__) / "style.yml"

    @classmethod
    def default_style_file(cls):
        return cls.DEFAULT_STYLE_FILE

    def __post_init__(self):
        if isinstance(self.nir_graph, (str, pathlib.Path)):
            self.nir_graph = nir.read(self.nir_graph)

        if self.style_file is not None and not isinstance(self.style_file, pathlib.Path):
            # Translate from string
            self.style_file = pathlib.Path(self.style_file)
        elif self.style_file is None:
            # Insert default
            self.style_file = self.DEFAULT_STYLE_FILE

        self.style_dict = self.__load_style_file()
        self.viz_graph = self.__construct_graph()

    def __load_style_file(self) -> typing.Dict[str, typing.Dict[str, str]]:
        assert self.style_file is not None
        with open(self.style_file, 'r') as f:
            config = yaml.safe_load(f)
        return config

    def __pick_style(self, name: str) -> typing.Dict[str, str]:
        categories = self.style_dict['node-categories']
        for cat_id in categories:
            cat = categories[cat_id]
            if name in cat['patterns']:
                return cat['attributes']

        return self.style_dict['defaults']['node']['attributes']

    # Style files written before the "orientation" key existed used "draw-direction".
    LEGACY_DRAW_DIRECTION = {'left-right': 'horizontal', 'top-bottom': 'vertical'}

    def __get_rankdir(self) -> str:
        if self.orientation is None:
            meta = self.style_dict.get("meta-categories") or {}
            if "orientation" in meta:
                self.orientation = meta["orientation"]
                source = f"{self.style_file} [meta-categories/orientation]"
            elif "draw-direction" in meta:
                legacy = meta["draw-direction"]
                self.orientation = self.LEGACY_DRAW_DIRECTION.get(legacy, legacy)
                source = f"{self.style_file} [meta-categories/draw-direction]"
            else:
                self.orientation = "horizontal"
                source = "default"
        else:
            source = "argument \"orientation\""

        rankdirMap = {'vertical': "TB",
                      'horizontal': "LR"}
        try:
            return rankdirMap[self.orientation]
        except KeyError as x:
            raise ValueError(f'invalid value \"{x.args[0]}\" in {source}: must be either {list(rankdirMap.keys())}')


    def __construct_graph(self) -> graphviz.Digraph:
        viz_graph = graphviz.Digraph(format="svg",
                                     graph_attr={'rankdir': self.__get_rankdir()})
        # Generate nodes
        for node_id in self.nir_graph.nodes:
            name = type(self.nir_graph.nodes[node_id]).__name__
            style = self.__pick_style(name)
            viz_graph.node(node_id, label=name, **style)

        # Generate edges
        for src_id, tgt_id in self.nir_graph.edges:
            viz_graph.edge(src_id, tgt_id)

        return viz_graph

    def show(self) -> None:
        if importlib.util.find_spec("IPython"):
            import IPython

            svg_output = self.viz_graph.pipe(format="svg")
            image = IPython.display.SVG(svg_output)
            IPython.display.display(image)
        else:
            print("error: cannot display graph: no IPython environment detected.")

    def to_image(self, dpi: typing.Optional[int] = None) -> PIL.Image.Image:
        graph = self.viz_graph
        if dpi is not None:
            graph = graph.copy()
            graph.graph_attr['dpi'] = str(dpi)
        png_bytes = graph.pipe(format="png")
        return PIL.Image.open(io.BytesIO(png_bytes))

    def save(self, path: typing.Union[str, pathlib.Path], dpi: typing.Optional[int] = None) -> None:
        path = pathlib.Path(path)
        if path.suffix.lower() == ".svg":
            path.write_text(str(self))
        else:
            self.to_image(dpi=dpi).save(path)

    def __repr__(self) -> str:
        return self.viz_graph.pipe(format="svg", encoding="utf-8")
