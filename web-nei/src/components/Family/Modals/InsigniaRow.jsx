/**
 * One insignia row: a role and every mandate held in it.
 *
 * With more than one mandate the row is a real button that expands to the
 * individual years; with a single mandate it is a plain, inert row.
 */

import PropTypes from "prop-types";
import classNames from "classnames";
import { motion, AnimatePresence } from "framer-motion";
import MaterialSymbol from "components/MaterialSymbol";
import { formatYear, formatYearRange } from "pages/Family/utils";

const ROW_CLASSNAME = "flex w-full items-center gap-3 p-3 rounded-xl bg-base-200/50 text-left transition-colors";

const InsigniaRowContent = ({ entry, isExpandable, isExpanded }) => (
    <>
        {/* Dynamic icon from backend */}
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-base-300 flex-shrink-0">
            {entry.icon ? (
                <img src={entry.icon} alt="" className="h-6 w-6 object-contain" />
            ) : (
                <MaterialSymbol icon="badge" size={20} className="text-base-content/50" />
            )}
        </div>
        <div className="flex-1 min-w-0">
            <div className="font-medium truncate">{entry.roleName}</div>
            <div className="text-sm text-base-content/50">
                {formatYearRange(entry.years, entry.format)}
                {isExpandable && (
                    <span className="ml-2 badge badge-xs badge-ghost align-middle">
                        {entry.mandates} mandatos
                    </span>
                )}
            </div>
        </div>
        {isExpandable && (
            <MaterialSymbol
                icon="expand_more"
                size={20}
                className={classNames(
                    "text-base-content/40 transition-transform flex-shrink-0",
                    isExpanded && "rotate-180"
                )}
            />
        )}
    </>
);

const EntryShape = PropTypes.shape({
    roleKey: PropTypes.string,
    roleName: PropTypes.string,
    icon: PropTypes.string,
    format: PropTypes.string,
    years: PropTypes.arrayOf(PropTypes.number),
    mandates: PropTypes.number,
});

InsigniaRowContent.propTypes = {
    entry: EntryShape.isRequired,
    isExpandable: PropTypes.bool.isRequired,
    isExpanded: PropTypes.bool.isRequired,
};

const InsigniaRow = ({ entry, isExpanded, onToggle }) => {
    const isExpandable = entry.mandates > 1;

    if (!isExpandable) {
        return (
            <div className={ROW_CLASSNAME}>
                <InsigniaRowContent entry={entry} isExpandable={false} isExpanded={false} />
            </div>
        );
    }

    return (
        <div>
            <button
                type="button"
                className={classNames(ROW_CLASSNAME, "hover:bg-base-200")}
                aria-expanded={isExpanded}
                onClick={() => onToggle(entry.roleKey)}
            >
                <InsigniaRowContent entry={entry} isExpandable isExpanded={isExpanded} />
            </button>

            <AnimatePresence initial={false}>
                {isExpanded && (
                    <motion.ul
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="ml-12 mt-1 space-y-1 border-l border-base-content/10 pl-4"
                    >
                        {entry.years.map((year) => (
                            <li key={`${entry.roleKey}-${year}`} className="text-sm text-base-content/60">
                                {formatYear(year, entry.format)}
                            </li>
                        ))}
                    </motion.ul>
                )}
            </AnimatePresence>
        </div>
    );
};

InsigniaRow.propTypes = {
    entry: EntryShape.isRequired,
    isExpanded: PropTypes.bool.isRequired,
    onToggle: PropTypes.func.isRequired,
};

export default InsigniaRow;
