// Đọc đường sức khám: mời một phần danh sách thì mỗi cách xếp gặp bao nhiêu phần số người từng đột quỵ, và mức mời đó
// có đáng dùng mô hình không. Cùng phép tính với goal.expected và goal.verdict của stroke_advisor/goal.py (tests/test_goal.py
// so hai bên); câu chữ và mốc của kết luận do máy chủ gửi kèm. Trang đợt khám và trang xem thử (docs/index.html) dùng chung.
(function (root) {
  'use strict';

  function decimal(value) { return value.toFixed(1).replace('.', ','); }
  function percent(share) { return Math.round(share * 100) + '%'; }

  // curve[i]: phần số ca gặp được khi mời (i + 1)% danh sách. Giữa hai mức liền nhau thì nội suy.
  function reach(curve, share) {
    var at = Math.min(Math.max(share, 0), 1) * 100, low = Math.floor(at);
    function value(index) { return index <= 0 ? 0 : curve[Math.min(index, 100) - 1]; }
    return value(low) + (value(low + 1) - value(low)) * (at - low);
  }

  function verdict(rules, found) {
    var model = found.model, count = found.risk_count, age = found.age_only;
    if (model <= 0) return '';
    for (var i = 0; i < rules.length; i += 1) {
      var rule = rules[i];
      var ahead = rule.ahead_from === undefined || model - count >= rule.ahead_from ||
        (rule.ratio_from !== undefined && model >= rule.ratio_from * count);
      if (model >= (rule.reach_from || 0) && ahead) {
        return rule.text.replace('{count}', decimal((model - count) * 100)).replace('{age}', decimal((model - age) * 100));
      }
    }
    return '';
  }

  root.StrokeGoal = {decimal: decimal, percent: percent, reach: reach, verdict: verdict};
})(typeof module !== 'undefined' && module.exports ? module.exports : window);
