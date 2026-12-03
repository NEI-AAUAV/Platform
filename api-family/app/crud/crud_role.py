"""
CRUD operations for Role collection.
"""

from typing import Dict, Optional, List

from app.core.year_format import resolve_year_format
from app.db.db import Role as RoleCollection
from app.schemas.role import RoleCreate, RoleUpdate


class CRUDRole:
    """CRUD operations for Role collection."""
    
    def __init__(self):
        self.collection = RoleCollection
    
    def stored_year_formats(self) -> Dict[str, Optional[str]]:
        """Map every role path to the ``year_display_format`` stored on it.

        A ``None`` value means the role inherits from its parent.
        """
        return {
            r["_id"]: r.get("year_display_format")
            for r in self.collection.find({}, {"year_display_format": 1})
        }

    @staticmethod
    def _with_resolved_format(
        role: Optional[dict], stored_formats: Dict[str, Optional[str]]
    ) -> Optional[dict]:
        """Return a copy of ``role`` carrying both the stored and resolved format.

        ``year_display_format`` becomes the resolved value (what clients render)
        and ``year_display_format_own`` keeps the stored one (what the admin UI
        edits), so "inherit" stays distinguishable from "explicitly civil".
        """
        if not role:
            return role

        return {
            **role,
            "year_display_format_own": role.get("year_display_format"),
            "year_display_format": resolve_year_format(role["_id"], stored_formats),
        }

    def _resolve_all(self, roles: List[dict]) -> List[dict]:
        """Resolve the format of every role in ``roles``."""
        stored_formats = self.stored_year_formats()
        return [self._with_resolved_format(r, stored_formats) for r in roles]

    def get(self, id: str) -> Optional[dict]:
        """Get role by ID (path format like '.1.5.')."""
        return self._with_resolved_format(
            self.collection.find_one({"_id": id}), self.stored_year_formats()
        )
    
    def get_multi(
        self, 
        *, 
        skip: int = 0, 
        limit: int = 100,
        show_only: bool = False,
        parent: Optional[str] = None
    ) -> List[dict]:
        """Get multiple roles with optional filters."""
        query = {}
        
        if show_only:
            query["show"] = True
        
        if parent is not None:
            query["super_roles"] = parent
        
        cursor = self.collection.find(query).skip(skip).limit(limit)
        return self._resolve_all(list(cursor))
    
    def get_children(self, parent_id: str) -> List[dict]:
        """Get all child roles of a parent role."""
        return self._resolve_all(list(self.collection.find({"super_roles": parent_id})))
    
    def get_tree(self) -> List[dict]:
        """Get all roles organized as a tree structure using MongoDB aggregation."""
        # Use aggregation to get sorted roles with projection
        pipeline = [
            {"$sort": {"_id": 1}},  # Sort by path order
            {"$project": {
                "_id": 1,
                "name": 1,
                "short": 1,
                "show": 1,
                "super_roles": 1,
                "icon": 1,
                "hidden": 1,
                "female_name": 1,
                "year_display_format": 1
            }}
        ]
        
        all_roles = list(self.collection.aggregate(pipeline))
        
        if not all_roles:
            return []
        
        # Create lookup dict
        stored_formats = self.stored_year_formats()
        roles_by_id = {}
        for r in all_roles:
            resolved = self._with_resolved_format(r, stored_formats)
            role_dict = {**resolved, "id": r["_id"], "children": []}
            roles_by_id[r["_id"]] = role_dict
        
        # Build tree
        roots = []
        for orig_id, role in roles_by_id.items():
            super_role = role.get("super_roles", "")
            if super_role == "":
                roots.append(role)
            elif super_role in roles_by_id:
                roles_by_id[super_role]["children"].append(role)
            else:
                # Orphaned role: super_roles points to non-existent parent
                # Include as root for consistency with user tree handling
                roots.append(role)
        
        return roots
    
    def count(self, query: dict = None) -> int:
        """Count roles matching query."""
        return self.collection.count_documents(query or {})
    
    def create(self, *, obj_in: RoleCreate) -> dict:
        """Create new role."""
        # Generate next ID based on parent
        if obj_in.super_roles:
            # Find max ID under this parent
            siblings = list(self.collection.find({"super_roles": obj_in.super_roles}))
            if siblings:
                max_num = max(int(s["_id"].rstrip('.').split('.')[-1]) for s in siblings)
                next_num = max_num + 1
            else:
                next_num = 1
            new_id = f"{obj_in.super_roles}{next_num}."
        else:
            # Root level
            roots = list(self.collection.find({"super_roles": ""}))
            if roots:
                max_num = max(int(r["_id"].strip('.')) for r in roots)
                next_num = max_num + 1
            else:
                next_num = 1
            new_id = f".{next_num}."
        
        doc = obj_in.model_dump()
        doc["_id"] = new_id
        
        self.collection.insert_one(doc)
        return self.get(new_id)
    
    def update(self, *, id: str, obj_in: RoleUpdate) -> Optional[dict]:
        """Update role by ID."""
        update_data = obj_in.model_dump(exclude_unset=True)
        
        if not update_data:
            return self.get(id)
        
        from pymongo.collection import ReturnDocument
        result = self.collection.find_one_and_update(
            {"_id": id},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER
        )
        return self._with_resolved_format(result, self.stored_year_formats())
    
    def delete(self, *, id: str) -> bool:
        """Delete role by ID."""
        result = self.collection.delete_one({"_id": id})
        return result.deleted_count > 0
    
    def exists(self, id: str) -> bool:
        """Check if role exists."""
        return self.collection.count_documents({"_id": id}, limit=1) > 0


# Singleton instance
role = CRUDRole()
