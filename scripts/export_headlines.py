import os
import sys
import json
import pandas as pd
from datetime import datetime
import psycopg2.extensions
from typing import List, Dict, Any

# Ensure we can import from src
try:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    SCRIPT_DIR = os.path.abspath('')
    
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

from src.management.db_utils import get_db_connection
from src.delivery import config

OUTPUT_PATH = os.path.join(ROOT_DIR, "portal", "src", "data", "headlines.json")

def fetch_top_headlines(conn: psycopg2.extensions.connection, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Fetches top scoring articles matching the current scope configuration.
    """
    print("Fetching top headlines for export...")
    
    # Query to fetch articles with their anchors and scores
    # We fetch relevant columns to filter and sort
    sql = f"""
        SELECT
            a.id,
            a.title,
            a.link as url,
            src.name as source,
            src.category,
            aal.similarity_score as score,
            sa.name as anchor_name
        FROM articles a
        JOIN article_anchor_links aal ON a.id = aal.article_id
        JOIN sources src ON a.source_id = src.id
        JOIN semantic_anchors sa ON aal.anchor_id = sa.id
        WHERE
            a.created_at > NOW() - INTERVAL '{config.LOOKBACK_HOURS} HOURS'
            AND (a.is_org_highlight = TRUE OR aal.is_anchor_highlight = TRUE OR aal.similarity_score >= {config.MIN_SCORE})
    """
    
    df = pd.read_sql_query(sql, conn)
    
    if df.empty:
        print("No articles found in the lookback period.")
        return []

    # Process to unique articles with filtering
    valid_articles = []
    
    # Config filters
    allowed_anchors = config.ALLOWED_ANCHORS
    allowed_types = config.ALLOWED_ANCHOR_TYPES
    
    grouped = df.groupby('id')
    
    for aid, group in grouped:
        # Check filters
        anchors = group['anchor_name'].unique().tolist()
        keep = False
        
        # Logic matches src/delivery/engine.py filter_by_scope
        if not allowed_anchors and not allowed_types:
            keep = True
        else:
            if allowed_anchors:
                 if any(a in allowed_anchors for a in anchors):
                     keep = True
            
            if not keep and allowed_types:
                for anchor in anchors:
                    for atype in allowed_types:
                         # Match "TYPE:" prefix
                         if anchor.upper().startswith(f"{atype.upper()}:"):
                             keep = True
                             break
                    if keep: break
        
        if keep:
            # Get best entry (max score) for this article
            # We want the highest score across all its anchor matches
            best_idx = group['score'].idxmax()
            best_row = group.loc[best_idx]
            
            valid_articles.append({
                "title": best_row['title'].strip(),
                "source": best_row['source'].strip(),
                "score": float(best_row['score']),
                "url": best_row['url'].strip(),
                "category": best_row['category'].strip()
            })
            
    # Sort by score desc
    valid_articles.sort(key=lambda x: x['score'], reverse=True)
    
    return valid_articles[:limit]

def main(conn=None):
    should_close = False
    if conn is None:
        try:
            conn = get_db_connection()
            should_close = True
        except Exception as e:
            print(f"Failed to connect to database: {e}")
            return

    try:
        headlines = fetch_top_headlines(conn)
        
        output_data = {
            "updated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "headlines": headlines
        }
        
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
            
        print(f"Successfully exported {len(headlines)} headlines to {OUTPUT_PATH}")
        
    except Exception as e:
        print(f"Error exporting headlines: {e}")
        raise e
        
    finally:
        if should_close and conn:
            conn.close()

if __name__ == "__main__":
    main()
