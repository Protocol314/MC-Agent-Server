"""Exact Vanilla release pins. Never look up a moving version during deployment."""
from dataclasses import dataclass

from .job import require


@dataclass(frozen=True)
class VanillaRelease:
    version: str
    java: int
    data_version: int
    protocol: int
    server_object: str
    sha256: str

    @property
    def server_url(self):
        return f"https://piston-data.mojang.com/v1/objects/{self.server_object}/server.jar"

    # Compare only pinned releases, never sort dotted strings (e.g. 1.21.10).
    @property
    def has_tick_query(self):
        return self.data_version >= 3698  # 1.20.3

    @property
    def can_pause_when_empty(self):
        return self.data_version >= 4080  # 1.21.2

    @property
    def has_dimension_borders(self):
        return self.data_version >= 4554  # 1.21.9

    @property
    def has_spawn_compound(self):
        return self.data_version >= 4554  # 1.21.9

    @property
    def has_spawn_chunks(self):
        return self.data_version < 4554  # removed in 1.21.9

    @property
    def separate_world_data(self):
        return self.data_version >= 4786  # 26.1

    @property
    def overworld(self):
        return "dimensions/minecraft/overworld" if self.separate_world_data else "."

    @property
    def has_block_state_ids(self):
        return self.data_version >= 5023  # 26.3

    @property
    def chunk_status_key(self):
        return "status" if self.data_version >= 5136 else "Status"  # 26.4

    @property
    def has_block_biomes(self):
        return self.data_version >= 5136  # 26.4


LEGACY = "1.21.7"
DEFAULT = "26.4.1"

# Official Mojang server object IDs and SHA-256 of the corresponding full downloads.
RELEASES = {profile.version: profile for profile in (
    VanillaRelease("1.19.4", 17, 3337, 762, "8f3112a1049751cc472ec13e397eade5336ca7ae",
                   "a524a10da550741785c8c3a0fb39047f106b0c7c2cfa255e8278cb6f1abe3f53"),
    VanillaRelease("1.20", 17, 3463, 763, "15c777e2cfe0556eef19aab534b186c0c6f277e1",
                   "ff41c542cec182ce74508a5e42194e0f4009341de75f0a7bf770d18cf701d56b"),
    VanillaRelease("1.20.1", 17, 3465, 763, "84194a2f286ef7c14ed7ce0090dba59902951553",
                   "3af73a9dc5a102e38147946360dd27d4d70bae7055bf91cf2151cd5d121b79e0"),
    VanillaRelease("1.20.2", 17, 3578, 764, "5b868151bd02b41319f54c8d4061b8cae84e665c",
                   "1daee4838569ad46e41f0a6f459684c500c7f2685356a40cfb7e838d6e78eae8"),
    VanillaRelease("1.20.3", 17, 3698, 765, "4fb536bfd4a83d61cdbaf684b8d311e66e7d4c49",
                   "36ed89be93f182034df0678bce957b5442f0c6905f41e94ff6a0521b2e138bae"),
    VanillaRelease("1.20.4", 17, 3700, 765, "8dd1a28015f51b1803213892b50b7b4fc76e594d",
                   "c03fa6f39daa69ddf413c965a3a83084db746a7a138ce535a693293b5472d363"),
    VanillaRelease("1.20.5", 21, 3837, 766, "79493072f65e17243fd36a699c9a96b4381feb91",
                   "f8f6a38fededc12d6bbac21e5341c168a7c9bf4ef90193fcf0abcc1366c42bac"),
    VanillaRelease("1.20.6", 21, 3839, 766, "145ff0858209bcfc164859ba735d4199aafa1eea",
                   "c6d01d018ca782e506f0ec60652d47fd565078be9122b625c1681bc86c29c7ec"),
    VanillaRelease("1.21", 21, 3953, 767, "450698d1863ab5180c25d7c804ef0fe6369dd1ba",
                   "c96394da86f9d9f9ef7ca2d2ee1f2f0980c29b7aa5c94b43c02c50435dbcf53f"),
    VanillaRelease("1.21.1", 21, 3955, 767, "59353fb40c36d304f2035d51e7d6e6baa98dc05c",
                   "e3bc55693e93cda0188f2e60aea28113fc647c5e85a15fa3d1b347349231b4bb"),
    VanillaRelease("1.21.2", 21, 4080, 768, "7bf95409b0d9b5388bfea3704ec92012d273c14c",
                   "3bcbca82b23b0a13f745e25ca5956e33a6f4ccfb5ed451b961c943c0f790418d"),
    VanillaRelease("1.21.3", 21, 4082, 768, "45810d238246d90e811d896f87b14695b7fb6839",
                   "e153b89b02c0839cdf5e8c1d57c80dd42a3fffb80c60817632080c041bf8afb5"),
    VanillaRelease("1.21.4", 21, 4189, 769, "4707d00eb834b446575d89a61a11b5d548d8c001",
                   "1066970b09e9c671844572291c4a871cc1ac2b85838bf7004fa0e778e10f1358"),
    VanillaRelease("1.21.5", 21, 4325, 770, "e6ec2f64e6080b9b5d9b471b291c33cc7f509733",
                   "ae7681dadce21b6b4017d28e7eb567d86b6c100a6969994f540b9e54f812dc29"),
    VanillaRelease("1.21.6", 21, 4435, 771, "6e64dcabba3c01a7271b4fa6bd898483b794c59b",
                   "08abf384c48afb9e822144ad8a99166482857994389269e26c6a04c6c91d9171"),
    VanillaRelease("1.21.7", 21, 4438, 772, "05e4b48fbc01f0385adb74bcff9751d34552486c",
                   "b955b8f75d811cc326179472174941358eeaf97a68999ee119ccd3873350c4ee"),
    VanillaRelease("1.21.8", 21, 4440, 772, "6bce4ef400e4efaa63a13d5e6f6b500be969ef81",
                   "2349d9a8f0d4be2c40e7692890ef46a4b07015e7955b075460d02793be7fbbe7"),
    VanillaRelease("1.21.9", 21, 4554, 773, "11e54c2081420a4d49db3007e66c80a22579ff2a",
                   "ebc5161abcd57523c14a04ce108f0b671da0d0d74a28926b19a7d139ebabaf31"),
    VanillaRelease("1.21.10", 21, 4556, 773, "95495a7f485eedd84ce928cef5e223b757d2f764",
                   "5bb64dc47379903e8f288bd6a4b276e889075c5c0f4c0b714e958d835c1874e7"),
    VanillaRelease("1.21.11", 21, 4671, 774, "64bb6d763bed0a9f1d632ec347938594144943ed",
                   "f83b8e093865806f931c7e34aae41b177d4c076335263dd124c75d6d65dd1726"),
    VanillaRelease("26.1", 25, 4786, 775, "3872a7f07a1a595e651aef8b058dfc2bb3772f46",
                   "98ab064389a8b34d48ac3d4c5ed858dd9433d0dfd1a12e1cbbda916448d92994"),
    VanillaRelease("26.1.1", 25, 4788, 775, "49c8195703ad0ba4f0a4efbccfd85a4a8ca57431",
                   "d792784979722dc35144acffb953554e707445c62450550044c4281e632cbbcc"),
    VanillaRelease("26.1.2", 25, 4790, 775, "97ccd4c0ed3f81bbb7bfacddd1090b0c56f9bc51",
                   "cd47e7c38328f64768fd17af8fcd8b22496b40b63d4ffee81e71ae059fedcb42"),
    VanillaRelease("26.2", 25, 4903, 776, "823e2250d24b3ddac457a60c92a6a941943fcd6a",
                   "cdacdfb25898de5e4b4b0e5ddcc2722f77067e46605709c2d886c000ebb63ec5"),
    VanillaRelease("26.3", 25, 5023, 777, "33680f5f2ac32864d6d7cf5e56a705fdb3e05f4c",
                   "d052f14d7a173734fba553711e5b570162e2f2a313267ee31a21b975a679be64"),
    VanillaRelease("26.4", 25, 5136, 778, "61082a6d523bb729ae1e775a0c3c74bdee576c27",
                   "1b7108022d738aa558ae4834cc361f9fc0082f63b9d4962f21b191866e62465d"),
    VanillaRelease("26.4.1", 25, 5141, 779, "20079a472e74225dc17f924ae69eb7710b372f58",
                   "ca9ff6a1b27e603d4abb3660eb00884019675471f8cfe99a4f4659d2c79ffa96"),
)}


def resolve(version):
    require(isinstance(version, str) and version in RELEASES,
            "choose an exact Vanilla release from " + ", ".join(RELEASES))
    return RELEASES[version]


def city_release(spec):
    # Preserve the original digest and checkpoints of versionless 1.21.7 cities.
    return resolve(spec.get("minecraft_version", LEGACY))
