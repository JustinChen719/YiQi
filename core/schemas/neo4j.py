from enum import Enum
from pydantic import BaseModel, Field


class EntityType(Enum):
    """
    实体类型：定义节点的本质属性
    """

    PERSON = "Entity:Person"  # 具体的人
    ORG = "Entity:Org"  # 组织、公司、学校、社团
    LOC = "Entity:Loc"  # 地点、城市、国家、虚拟空间
    EVENT = "Entity:Event"  # 事件、节日、活动、时间节点
    OBJECT = "Entity:Object"  # 物品、产品、工具、食物
    CONCEPT = "Entity:Concept"  # 概念、技能、学科、情感、语言、习惯

    @classmethod
    def get_intro(cls) -> str:
        intro = ""
        for item in cls:
            intro += f"- **{item.value}**: {ENTITY_DEFINITIONS[item]}\n"
        return intro


ENTITY_DEFINITIONS = {
    EntityType.PERSON: "A specific person with a unique identity.",
    EntityType.ORG: "A group of people with a common purpose or function.",
    EntityType.LOC: "A place or location with specific geographical or virtual coordinates.",
    EntityType.EVENT: "A significant moment or occurrence in time.",
    EntityType.OBJECT: "A physical item or product with tangible properties.",
    EntityType.CONCEPT: "An abstract idea, skill, or attribute without a physical embodiment.",
}


class FactType(Enum):
    """
    关系类型：定义边（Edge）的语义
    严格遵循：Entity_A (Subject) -> Fact_Type -> Entity_B (Object)
    """

    IS_A = "IS_A"
    HAS = "HAS"
    LIKES = "LIKES"
    DISLIKES = "DISLIKES"
    WANTS = "WANTS"
    ASSOCIATED_WITH = "ASSOCIATED_WITH"
    MEMBER_OF = "MEMBER_OF"
    LOCATED_AT = "LOCATED_AT"
    PARTICIPATED_IN = "PARTICIPATED_IN"
    ORIGINATED_FROM = "ORIGINATED_FROM"

    @classmethod
    def get_intro(cls) -> str:
        intro = ""
        for item in cls:
            intro += f"{item.value}: {RELATIONSHIP_DEFINITIONS[item]}\n"
        return intro


RELATIONSHIP_DEFINITIONS = {
    FactType.IS_A: (
        "Entity A (Instance) is defined as a type of Entity B (Category/Role). "
        "Use for professions, titles, or taxonomic classification."
    ),
    FactType.HAS: (
        "Entity A (Owner/Whole) possesses or contains Entity B (Attribute/Part/Item). "
        "Use for ownership, skills, traits, or medical conditions."
    ),
    FactType.LIKES: (
        "Entity A (Sentient) expresses positive sentiment towards Entity B (Target). "
        "Use for preferences, hobbies, or favorites."
    ),
    FactType.DISLIKES: (
        "Entity A (Sentient) expresses negative sentiment towards Entity B (Target). "
        "Use for aversions, allergies, or annoyances."
    ),
    FactType.WANTS: (
        "Entity A (Agent) desires or intends to acquire/achieve Entity B (Goal/Object). "
        "Use for future plans, goals, or wishlists."
    ),
    FactType.ASSOCIATED_WITH: (
        "Entity A (Person/Org) is socially or professionally connected to Entity B (Person/Org). "
        "Use for family, friends, or partnerships where hierarchy is unclear."
    ),
    FactType.MEMBER_OF: (
        "Entity A (Member) belongs to or works for Entity B (Group/Org). "
        "Use for employment, school enrollment, or club membership."
    ),
    FactType.LOCATED_AT: (
        "Entity A (Object/Person) is physically situated within Entity B (Place). "
        "Use for residence, current location, or object placement."
    ),
    FactType.PARTICIPATED_IN: (
        "Entity A (Agent) was involved in the occurrence of Entity B (Event). "
        "Use for past actions, attended events, or completed milestones."
    ),
    FactType.ORIGINATED_FROM: (
        "Entity A (Entity) comes from or was created in Entity B (Source/Place). "
        "Use for hometowns, birthplaces, or product origins."
    ),
}


class NEO4JResult(BaseModel):
    fact_id: str = Field(description="The unique identifier of the fact")
    entity_a_id: str = Field(description="The unique identifier of entity A")
    entity_b_id: str = Field(description="The unique identifier of entity B")
